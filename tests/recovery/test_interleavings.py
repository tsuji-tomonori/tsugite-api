"""二つの要求を指定の順序で止めて進め、確定した行と再送後の外部効果を検査する。"""

import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event as Signal

import pytest
from app.apis.consumer import gateway
from app.apis.organization import admin_roles, members, unit_lifecycle
from sqlalchemy import event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from starlette.requests import Request
from starlette.responses import Response
from starlette.testclient import TestClient
from tsugite_db.models import Access, Event
from tsugite_db.session import engine, session

from packages.backend.tests.conftest import contract_cache as contract_cache
from packages.backend.tests.conftest import portal as portal
from tests.recovery.contracts import states
from tests.recovery.schedules import SCHEDULES, outcomes
from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset
from tests.support.obligation_trace import row_changes
from tests.support.table_crud import snapshot


@contextmanager
def independent(portal):
    """要求ごとに専用の物理接続を保持し、確定後にプールから同じ接続を取り直さない。"""
    connections = []

    def pinned():
        with engine().connect() as connection, Session(connection, expire_on_commit=False) as db:
            connections.append(connection.connection.driver_connection)
            yield db

    portal.app.dependency_overrides[session] = pinned
    try:
        yield
        assert len(connections) == len(set(connections)) == 2, "[independent-connections]"
    finally:
        del portal.app.dependency_overrides[session]


class Ordered:
    """同じ版の読取りと判断の後、SQLを送る前に両方を停止する。"""

    def __init__(self):
        self.arrived = [Signal(), Signal()]
        self.release = [Signal(), Signal()]
        self.seen = {}

    def pause(self, i, revision):
        assert i not in self.seen
        self.seen[i] = revision
        self.arrived[i].set()
        assert self.release[i].wait(20), "確定の許可がありません"

    def race(self, portal, calls, trace):
        (winner,) = trace[-1]["committed"]["#set"]
        with independent(portal), ThreadPoolExecutor(max_workers=2) as executor:
            try:
                futures = []
                for i, call in enumerate(calls):
                    future = executor.submit(call)
                    futures.append(future)
                    if not self.arrived[i].wait(10):
                        raise AssertionError(
                            f"接続{i}が同期点に達しません {future.result(timeout=1).status_code}"
                        )
                assert self.seen[0] == self.seen[1] > 0, "[shared-version]"
                self.release[winner].set()
                futures[winner].result(timeout=10).raise_for_status()
                confirmed = snapshot()
                self.release[1 - winner].set()
                codes = [f.result(timeout=10).status_code for f in futures]
                assert codes == outcomes(trace), f"[race-outcome] {codes}"
                assert snapshot() == confirmed, "[loser-writes]"
                return codes, confirmed
            finally:
                for signal in self.release:
                    signal.set()


def observed(before, after):
    return [
        {
            "table": table,
            "change": "insert" if not old else "delete" if not new else "update",
            "columns": fields,
            "oldRevision": old.get("revision"),
            "newRevision": new.get("revision"),
        }
        for table, _, old, new, fields in row_changes(before, after)
    ]


def audits(before, after):
    old, new = before["audit_events"], after["audit_events"]
    assert old.items() <= new.items()
    return Counter(new[key]["action"] for key in new.keys() - old.keys())


def report(record_property, case, before, confirmed, final, codes, **details):
    assert before["notices"] == confirmed["notices"] == final["notices"], "[notice-duplicate]"
    record_property(
        "interleaving",
        json.dumps(
            {
                "case": case,
                "order": SCHEDULES[case][1],
                "codes": codes,
                "committed": observed(before, confirmed),
                "afterRetry": observed(confirmed, final),
                "actions": audits(before, final),
                "notifications": 0,
                **details,
            },
            ensure_ascii=False,
            sort_keys=True,
        ),
    )


def invite(portal, admin):
    email = "next-admin@example.test"
    person = (
        portal.post(
            "/api/members",
            headers=admin,
            json={"email": email, "full_name": "担当 太郎", "project": "supply"},
        )
        .raise_for_status()
        .json()
    )
    return person["subject"], headers(portal, email)


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("demote", marks=pytest.mark.case_detail("最初の管理者が自分の権限を先に外す")),
        pytest.param("delete", marks=pytest.mark.case_detail("引継ぎ予定の管理者を先に削除する")),
    ],
)
def test_admin_delete(portal, monkeypatch, case, record_property):
    """同じ版から管理者剥奪と利用者削除を行い、確定した一方だけを残して再送時も最後の一人を守る。"""
    trace = states(f"interleavings.{case}Test")
    actor = headers(portal, "admin")
    peer, token = invite(portal, actor)
    peer_url = "/api/members/" + peer
    portal.put(peer_url + "/admin-role", headers=actor, json={"admin": True}).raise_for_status()
    before = snapshot()
    gate = Ordered()
    save = admin_roles.save_admins

    def stop(i):
        def replace(db, value):
            gate.pause(i, db.info["admin_roles"].revision)
            save(db, value)

        return replace

    def demote():
        return portal.put("/api/members/admin/admin-role", headers=actor, json={"admin": False})

    def delete():
        return portal.delete(peer_url, headers=actor)

    with monkeypatch.context() as patch:
        patch.setattr(admin_roles, "save_admins", stop(0))
        patch.setattr(members, "save_admins", stop(1))
        codes, confirmed = gate.race(portal, [demote, delete], trace)
    roster = confirmed["directory_tree"][("admin_roles",)]
    expected = [["admin", peer][i] for i in trace[-1]["admins"]["#set"]]
    assert json.loads(roster["units"]) == expected and expected, "[last-effective-admin]"
    assert roster["revision"] == gate.seen[0] + 1
    assert confirmed["portal_members"][(peer,)]["deleted"] == (case == "delete")
    assert confirmed["affiliations"] == before["affiliations"]
    assert audits(before, confirmed) == {"member.delete" if case == "delete" else "admin.revoke": 1}
    if case == "demote":
        assert delete().status_code == 403, "[retry-admin-auth]"
    else:
        assert demote().status_code == 409, "[retry-last-member]"
        assert delete().status_code == 200
    final = snapshot()
    assert final == confirmed, "[admin-retry-audit]"
    if case == "demote":
        assert portal.get("/api/me", headers=token).raise_for_status().json()["admin"]

    report(record_property, case, before, confirmed, final, codes, readVersion=gate.seen[0])


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            "approve",
            marks=pytest.mark.case_detail("先に確定した承認の応答を失い、旧版と最新版で再送する"),
        ),
    ],
)
def test_parallel_approval(portal, monkeypatch, case, record_property):
    """並列の一方を確定し、古い判断の再送を拒否して再読込後だけ次の承認と合流を一度ずつ許す。"""
    trace = states(f"interleavings.{case}Test")
    admin, owner, user = (headers(portal, p) for p in ("admin", "provider", "consumer"))
    _, peer = invite(portal, admin)
    flow = [{"reviewer": "admin"}, {"reviewer": "member/supply"}, {"reviewer": "admin", "after": [0, 1]}]
    form = {**FORM, "offers": {"sandbox": {"route": "flow", "flow": flow}}}
    key = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()["id"]
    url = "/api/apis/" + key
    publish_asset(portal, url, owner).raise_for_status()
    right = (
        portal.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "再送"},
        )
        .raise_for_status()
        .json()
    )
    identity = right["id"]
    revision = right["revision"]

    def decide(i, version):
        return portal.post(
            "/api/requests/" + identity,
            headers=peer if i == 1 else admin,
            json={"action": "approve", "node": i, "revision": version, "reason": f"判断{i}"},
        )

    before = snapshot()
    gate = Ordered()

    def pause(db, context, instances):
        for row in db.dirty:
            if isinstance(row, Access) and row.id == identity:
                gate.pause(row.application["completed"][0], row.revision)

    event.listen(Session, "before_flush", pause)
    try:
        codes, confirmed = gate.race(
            portal, [lambda: decide(0, revision), lambda: decide(1, revision)], trace
        )
    finally:
        event.remove(Session, "before_flush", pause)
    assert audits(before, confirmed) == {"step.approve": 1}
    assert confirmed["access_rights"][(identity,)]["revision"] == revision + 1
    assert decide(1, revision).status_code == 409, "[fresh-approval]"
    assert decide(0, revision).status_code == 403
    assert snapshot() == confirmed, "[approval-retry-audit]"
    next_step = decide(1, revision + 1).raise_for_status().json()
    assert next_step["revision"] == revision + 2
    decide(2, revision + 2).raise_for_status()
    saved = snapshot()
    assert decide(2, revision + 2).status_code == 403
    final = snapshot()
    row = final["access_rights"][(identity,)]
    assert row["status"] == "approved" and row["revision"] == row["approval_revision"] == revision + 3
    assert [d["reason"] for d in json.loads(row["submission"])["decisions"]] == [
        "判断0",
        "判断1",
        "判断2",
    ]
    assert saved == final and audits(before, final) == {"step.approve": 2, "approve": 1}, (
        "[approval-count]"
    )
    report(record_property, case, before, confirmed, final, codes, readVersion=revision)


def extra_grant(portal, asset, user):
    """別環境の取下げ済みの申請を同居させ、移管や取消による巻き添えを検出する。"""
    identity = asset + "/finance/production"
    portal.post(
        "/api/apis/" + asset + "/requests",
        headers=user,
        json={"project": "finance", "environment": "production", "reason": "対象外"},
    ).raise_for_status()
    portal.post(
        "/api/requests/" + identity,
        headers=user,
        json={"action": "withdraw", "revision": 1, "reason": "対象外"},
    ).raise_for_status()
    return (identity,)


def revoke(portal, owner, identity, revision):
    return portal.post(
        "/api/requests/" + identity,
        headers=owner,
        json={"action": "revoke", "revision": revision, "reason": "失効"},
    )


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            "transfer",
            marks=pytest.mark.case_detail(
                "承認済みの権限を移管してから旧キーへの取消を確定しようとする"
            ),
        ),
        pytest.param(
            "revoke", marks=pytest.mark.case_detail("取消の後で移管前の古い権限を移そうとする")
        ),
    ],
)
def test_transfer_grant(portal, monkeypatch, case, record_property):
    """移管・取消が読んだ同じ承認版は一方だけに使い、再送でも取消済みの権限を復活させない。"""
    trace = states(f"interleavings.{case}Test")
    admin, owner, user = (headers(portal, p) for p in ("admin", "provider", "consumer"))
    key, _, _ = approved(portal, owner, user)
    other = extra_grant(portal, key, user)
    source, destination = key + "/finance/sandbox", key + "/delivery/sandbox"
    portal.put(
        "/api/workspace/units/delivery", headers=admin, json={"kind": "project", "name": "移管先"}
    ).raise_for_status()
    before = snapshot()
    prior = before["access_rights"][(source,)]
    revision = prior["revision"]
    gate = Ordered()
    move = unit_lifecycle.move_record

    def stage(db, row, identity, **changes):
        if isinstance(row, Access) and row.id == source:
            gate.pause(1, row.revision)
        return move(db, row, identity, **changes)

    def stage_cancel(db, context, instances):
        for row in db.dirty:
            if isinstance(row, Access) and row.id == source and row.status == "revoked":
                gate.pause(0, row.revision)

    def transfer():
        return portal.post(
            "/api/workspace/units/finance/transfer",
            headers=admin,
            json={"destination": "delivery", "receipt": True},
        )

    with monkeypatch.context() as patch:
        patch.setattr(unit_lifecycle, "move_record", stage)
        event.listen(Session, "before_flush", stage_cancel)
        try:
            codes, confirmed = gate.race(
                portal, [lambda: revoke(portal, owner, source, revision), transfer], trace
            )
        finally:
            event.remove(Session, "before_flush", stage_cancel)
    assert gate.seen[0] == revision
    rows = confirmed["access_rights"]
    assert rows[other] == before["access_rights"][other], "[unrelated-grant]"
    if case == "transfer":
        assert (source,) not in rows
        assert rows[(destination,)] == {**prior, "id": destination, "project": "delivery"}, (
            "[move-grant-version]"
        )
        assert audits(before, confirmed) == {"unit.transfer": 1}
        assert revoke(portal, owner, source, revision).status_code == 404
        revoke(portal, owner, destination, revision).raise_for_status()
        saved = destination
    else:
        assert (destination,) not in rows and rows[(source,)]["status"] == "revoked"
        assert audits(before, confirmed) == {"revoke": 1}
        assert transfer().raise_for_status().json()["receipt"]["moved_approved_grants"] == 0
        saved = source
    assert transfer().raise_for_status().json() == {"removed": True}
    final = snapshot()
    grants = final["access_rights"]
    assert grants.keys() == {(saved,), other} and grants[other] == before["access_rights"][other]
    assert grants[(saved,)]["status"] == "revoked" and grants[(saved,)]["revision"] == revision + 1, (
        "[revoked-stays-revoked]"
    )
    assert audits(before, final) == {"unit.transfer": 1, "revoke": 1}
    report(record_property, case, before, confirmed, final, codes, readVersion=revision)


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(
            "cancel", marks=pytest.mark.case_detail("受信中に別接続で取消を確定して上流を呼ばない")
        ),
        pytest.param(
            "sent",
            marks=pytest.mark.case_detail(
                "予約の確定から上流の応答までの間に取り消しても送信は一度発生する"
            ),
        ),
        pytest.param(
            "retryCancel",
            marks=pytest.mark.case_detail("予約の競合後に取消が確定したので再認可で拒否する"),
        ),
        pytest.param(
            "retry", marks=pytest.mark.case_detail("初回の予約競合後だけ再認可し履歴と送信を一度に保つ")
        ),
        pytest.param(
            "limit", marks=pytest.mark.case_detail("予約の競合が四回続く場合は送信せず再試行時刻を返す")
        ),
    ],
)
def test_dispatch_cancel(portal, monkeypatch, case, record_property):
    """取消の確定点と再試行ごとの認可、予約の上限、監査、呼出履歴、外部送信を区別する。"""
    trace = states(f"interleavings.{case}Test")
    owner, user = (headers(portal, p) for p in ("provider", "consumer"))
    key, _, path = approved(portal, owner, user)
    token = invocation_headers(portal, user)
    other = extra_grant(portal, key, user)
    identity = key + "/finance/sandbox"
    before = snapshot()
    version = before["access_rights"][(identity,)]["revision"]
    target = trace[-1]
    arrived, release = Signal(), Signal()
    checked, dispatched, rollbacks, attempts = [], [], [], []
    authorize = gateway.authorize
    stream = Request.stream

    def pause():
        assert not arrived.is_set()
        arrived.set()
        assert release.wait(20), "別接続の取消が完了しません"

    async def read(request):
        if case == "cancel" and request.url.path == path:
            assert checked == [0], "[initial-authorization]"
            pause()
            yield b""
            return
        async for chunk in stream(request):
            yield chunk

    def authorize_again(*args):
        checked.append(len(attempts))
        return authorize(*args)

    def dispatch(*args):
        if case == "sent":
            pause()
        dispatched.append(args[1])
        return Response(status_code=200)

    def fail_reservation(db, context):
        if any(isinstance(row, Event) and row.action == "invoke.start" for row in db.new):
            attempts.append(len(checked))
            if len(attempts) <= target["failures"]:
                cause = RuntimeError("予約を確定する前の競合")
                cause.sqlstate = "40001"
                raise OperationalError("commit", {}, cause)

    def after_rollback(db):
        if len(attempts) > len(rollbacks) and len(attempts) <= target["failures"]:
            rollbacks.append(snapshot())
            if case == "retryCancel":
                pause()

    monkeypatch.setattr(Request, "stream", read)
    monkeypatch.setattr(gateway, "authorize", authorize_again)
    monkeypatch.setattr(gateway, "dispatch", dispatch)
    confirmed = before
    codes = [0, 0]
    event.listen(Session, "after_flush", fail_reservation)
    event.listen(Session, "after_rollback", after_rollback)
    try:
        if case in {"cancel", "sent", "retryCancel"}:
            with independent(portal), ThreadPoolExecutor(max_workers=1) as pool:
                pending = pool.submit(portal.get, path, headers=token)
                try:
                    if not arrived.wait(10):
                        raise AssertionError(
                            f"[dispatch-barrier] {pending.result(timeout=1).status_code}"
                        )
                    with TestClient(portal.app) as writer:
                        codes[1] = revoke(writer, owner, identity, version).status_code
                    confirmed = snapshot()
                    assert confirmed["access_rights"][(identity,)]["status"] == "revoked"
                finally:
                    release.set()
                response = pending.result(timeout=10)
        else:
            response = portal.get(path, headers=token)
    finally:
        event.remove(Session, "after_flush", fail_reservation)
        event.remove(Session, "after_rollback", after_rollback)
    codes[0] = response.status_code
    final = snapshot()
    assert codes == outcomes(trace), f"[dispatch-status] {codes}"
    assert len(dispatched) == target["forwarded"], "[forward-count]"
    assert len(rollbacks) == target["failures"] and all(state == before for state in rollbacks), (
        "[retry-rollback]"
    )
    assert len(checked) == 1 + min(4, 1 + target["failures"]), "[retry-authorize]"
    assert len(attempts) == target["failures"] + target["forwarded"], "[retry-cap]"
    if case == "limit":
        assert response.headers["retry-after"] == "1"
    expected = {"invoke.start": 1, "invoke.end": 1} if target["forwarded"] else {"invoke.denied": 1}
    if codes[1]:
        expected["revoke"] = 1
        assert final["access_rights"][(identity,)]["revision"] == version + 1
        assert final["access_rights"][(identity,)]["status"] == "revoked"
    else:
        assert final["access_rights"] == before["access_rights"]
    assert final["access_rights"][other] == before["access_rights"][other]
    assert audits(before, final) == expected, "[invocation-audit-once]"
    (log,) = final["invocation_logs"].values()
    assert log["status"] == codes[0] and log["project"] == "finance"
    report(
        record_property,
        case,
        before,
        confirmed,
        final,
        codes,
        simulated40001=len(rollbacks),
        checks=len(checked),
        reservationAttempts=len(attempts),
        forwarded=len(dispatched),
    )
