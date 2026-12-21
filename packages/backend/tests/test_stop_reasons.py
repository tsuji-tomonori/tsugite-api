"""確定した理由の保存、対象別の閲覧、通常記録との分離を確かめる。"""

from app.core import request_logs
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from tsugite_db.models import StopReason
from tsugite_db.session import engine

from tests.support.catalog import approved, headers


def prepare_stop_targets(portal: TestClient) -> tuple[dict[str, str], dict[str, str], str]:
    """既存の部署・プロジェクト・商品にそれぞれ通常の管理関係を用意する。"""
    admin, lead, owner = (headers(portal, role) for role in ("admin", "consumer", "provider"))
    _, asset, _ = approved(portal, owner, lead)
    for key, kind, parent in (
        ("operations", "department", ""),
        ("related", "project", "operations"),
        ("unrelated", "project", ""),
    ):
        portal.put(
            "/api/workspace/units/" + key,
            headers=admin,
            json={"name": key, "kind": kind, "parent": parent},
        ).raise_for_status()
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "consumer", "unit_id": "operations", "leader": True},
    ).raise_for_status()
    return admin, lead, asset


def test_stop_reasons_follow_confirmed_transitions(portal: TestClient) -> None:
    """確定したAPI版・部署・プロジェクトの理由だけを同じ対象・停止の記録と結ぶ。"""
    admin, lead, asset = prepare_stop_targets(portal)
    auditor, owner = (headers(portal, role) for role in ("auditor", "provider"))

    department, project = ("/api/workspace/units/" + key + "/state" for key in ("operations", "related"))
    suspend = asset + "/suspension"

    def read(kind, key, actor, request_id=""):
        return portal.get(
            "/api/audit/stop-reason",
            headers=actor,
            params={"kind": kind, "key": key, "request_id": request_id},
        )

    inputs = (
        ("asset", asset.rsplit("/", 1)[-1], suspend, admin, {"stop_reason": "合成の商品保守"}),
        ("unit", "related", project, lead, {"stopped": True, "stop_reason": "合成の案件点検"}),
        ("unit", "operations", department, lead, {"stopped": True, "stop_reason": "合成の部署保守"}),
    )
    ids = {}
    for kind, key, path, actor, data in inputs:
        assert read(kind, key, actor).json() == {"stop_reason": None}
        params = {"suspended": True} if kind == "asset" else {}
        stopped = portal.put(path, headers=actor, params=params, json=data).raise_for_status()
        id_ = ids[key] = stopped.headers["x-request-id"]
        for allowed in (actor, auditor):
            result = read(kind, key, allowed, id_).raise_for_status()
            assert result.json() == {"stop_reason": data["stop_reason"]}
            assert result.headers["cache-control"] == "no-store"
        duplicate = portal.put(
            path, headers=actor, params=params, json={**data, "stop_reason": "合成の重複操作"}
        ).raise_for_status()
        assert read(kind, key, actor, duplicate.headers["x-request-id"]).json() == {"stop_reason": None}
        expected = data["stop_reason"] if kind == "asset" else None
        assert read(kind, key, actor).json() == {"stop_reason": expected}
        assert read(kind, key, actor, id_).json() == {"stop_reason": data["stop_reason"]}

    asset_key = asset.rsplit("/", 1)[-1]
    assert read("asset", asset_key, owner).status_code == 403
    assert read("unit", "unrelated", lead).status_code == 403
    assert read("unit", "related", lead, ids["operations"]).json() == {"stop_reason": None}
    for kind, key, path, actor, data in inputs:
        if kind == "asset":
            resumed = portal.put(path, headers=actor, params={"suspended": False})
            portal.put(path, headers=actor, params={"suspended": True}).raise_for_status()
        else:
            resumed = portal.put(path, headers=actor, json={"stopped": False})
            portal.put(path, headers=actor, json={"stopped": True}).raise_for_status()
        resumed.raise_for_status()
        assert read(kind, key, actor, resumed.headers["x-request-id"]).json() == {"stop_reason": None}
        assert read(kind, key, actor).json() == {"stop_reason": None}
        assert read(kind, key, actor, ids[key]).json() == {"stop_reason": data["stop_reason"]}


def test_stop_reason_is_never_in_standard_records(
    portal: TestClient, capsys, caplog, monkeypatch
) -> None:
    """失敗時に生の例外を渡さず、確定時も通常監査・通知・ログを専用記録と分ける。"""
    admin, lead, asset = prepare_stop_targets(portal)
    marker = "SYNTHETIC_STOP_REASON_ONLY_20261221 合成記録にだけ残す試験用理由"
    seen = []
    diagnostics = {}
    actions = {"set_suspension", "change_state"}
    previous_emit, previous_record = request_logs.emit, request_logs.record_error

    def record(request, exc, **fields):
        previous_record(request, exc, **fields)
        if request_logs.stop_write(request):
            regular = getattr(request.state, "diagnostics", {})
            assert "exception" not in regular
            safe = request.state.stop_diagnostics
            assert safe.keys() <= {"reason", "failed"} and marker not in str(safe)
            diagnostics[request.state.request_id] = safe["reason"]

    def emit(name, **fields):
        if fields["resource"] in actions:
            assert "exception" not in fields and marker not in str(fields)
            if fields["status"] >= 400:
                assert fields["reason"] in {
                    "RequestValidationError",
                    "RuntimeError",
                    "OperationalError",
                    "IntegrityError",
                }
        previous_emit(name, **fields)

    monkeypatch.setattr(request_logs, "record_error", record)
    monkeypatch.setattr(request_logs, "emit", emit)
    for path, actor, params, state in (
        (asset + "/suspension", admin, {"suspended": True}, {}),
        ("/api/workspace/units/related/state", lead, {}, {"stopped": True}),
    ):
        bad = portal.put(path, headers=actor, params=params, json={**state, "stop_reason": marker * 50})
        assert bad.status_code == 422 and marker not in bad.text
        assert diagnostics[bad.headers["x-request-id"]] == "RequestValidationError"
        assert not any("input" in item or "ctx" in item for item in bad.json()["detail"])

        def failed_transaction(kind):
            def fail(db):
                for row in (item for item in db.new if isinstance(item, StopReason)):
                    cause = RuntimeError(row.reason)
                    if kind is RuntimeError:
                        raise RuntimeError(row.reason) from cause
                    raise kind("INSERT INTO stop_reasons", {"reason": row.reason}, cause) from cause

            return fail

        for kind, status in ((OperationalError, 503), (IntegrityError, 409), (RuntimeError, 500)):
            fail = failed_transaction(kind)
            event.listen(Session, "before_commit", fail)
            try:
                # 共通基盤の409/503はこの公開操作の個別契約に含めず、
                # 既存と同じASGIアプリに通常のHTTPとして送って別に観測する。
                if kind is RuntimeError:
                    response = portal.put(
                        path, headers=actor, params=params, json={**state, "stop_reason": marker}
                    )
                else:
                    with TestClient(portal.app) as app:
                        response = app.put(
                            path, headers=actor, params=params, json={**state, "stop_reason": marker}
                        )
            finally:
                event.remove(Session, "before_commit", fail)
            assert response.status_code == status and marker not in response.text
            transaction = response.headers["x-request-id"]
            if kind is not RuntimeError:
                assert diagnostics[transaction] == kind.__name__
            with Session(engine()) as db:
                assert db.scalar(select(StopReason).where(StopReason.request_id == transaction)) is None
            audit = portal.get(
                "/api/audit", headers=admin, params={"request_id": transaction}
            ).raise_for_status()
            assert audit.json() == []
            if params:
                assert not portal.get(asset, headers=admin).raise_for_status().json()["suspended"]
            else:
                units = portal.get("/api/workspace", headers=admin).raise_for_status().json()["units"]
                assert not next(unit["stopped"] for unit in units if unit["id"] == "related")
        saved = portal.put(
            path, headers=actor, params=params, json={**state, "stop_reason": marker}
        ).raise_for_status()
        assert marker not in saved.text
        id_ = saved.headers["x-request-id"]
        seen.append(id_)
        target = (
            {"kind": "asset", "key": asset.rsplit("/", 1)[-1]}
            if params
            else {"kind": "unit", "key": "related"}
        )
        reading = portal.get(
            "/api/audit/stop-reason", headers=actor, params={**target, "request_id": id_}
        ).raise_for_status()
        assert (
            reading.json() == {"stop_reason": marker} and reading.headers["cache-control"] == "no-store"
        )

    for id_, operation in zip(seen, ("invoke.suspend", "unit.stop"), strict=True):
        response = portal.get("/api/audit", headers=admin, params={"request_id": id_}).raise_for_status()
        assert [row["action"] for row in response.json()] == [operation]
        assert marker not in response.text
    alerts = portal.get("/api/notifications", headers=lead).raise_for_status()
    assert marker not in alerts.text
    route = "/api/audit/stop-reason"
    params = {"kind": "unit", "key": "related"}
    assert portal.get(route, params=params).status_code == 401
    assert portal.get(route, headers=admin, params={**params, "kind": "other"}).status_code == 422

    def read_unavailable(_):
        raise RuntimeError("合成の限定履歴取得障害")

    with monkeypatch.context() as patch:
        patch.setattr("app.apis.organization.stop_reasons.units", read_unavailable)
        failed_read = portal.get(route, headers=lead, params=params)
    assert failed_read.status_code == 500 and marker not in failed_read.text
    captured = capsys.readouterr()
    for stream in (captured.out, captured.err, caplog.text):
        assert marker not in stream and "SYNTHETIC_STOP_REASON_ONLY_20261221" not in stream


def test_stop_reason_legacy_events_do_not_reuse_older_text(portal: TestClient) -> None:
    """旧版の履歴を引き継いでも、以前の停止理由は新しい停止に流用しない。"""
    from datetime import timedelta

    from tsugite_db.models import Event, now

    admin, lead, asset = prepare_stop_targets(portal)
    key = asset.rsplit("/", 1)[-1]
    for kind, target, person, path, params, data in (
        ("asset", key, admin, asset + "/suspension", {"suspended": True}, {}),
        ("unit", "related", lead, "/api/workspace/units/related/state", {}, {"stopped": True}),
    ):
        reason = "合成の前回保守"
        stop = portal.put(
            path, headers=person, params=params, json={**data, "stop_reason": reason}
        ).raise_for_status()
        clock = now() + timedelta(seconds=1)
        actions = (
            ("invoke.resume", "invoke.suspend") if kind == "asset" else ("unit.resume", "unit.stop")
        )
        # アプリだけ切り戻した場合と同じ形の通常監査履歴。旧版に理由の表は書かれない。
        with Session(engine()) as db, db.begin():
            for index, action in enumerate(actions):
                db.add(
                    Event(
                        at=clock + timedelta(seconds=index),
                        actor="admin",
                        owner="",
                        asset_id=target if kind == "asset" else "",
                        environment="",
                        project=target if kind == "unit" else "",
                        action=action,
                        detail="旧アプリの合成記録",
                        request_id=f"{kind}-old-{index}",
                    )
                )
        params = {"kind": kind, "key": target}
        route = "/api/audit/stop-reason"
        assert portal.get(route, headers=person, params=params).json() == {"stop_reason": None}
        assert portal.get(
            route, headers=person, params={**params, "request_id": stop.headers["x-request-id"]}
        ).json() == {"stop_reason": reason}
