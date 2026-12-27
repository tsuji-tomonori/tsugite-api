"""同じ問い合わせへの回答競合と、ボード取得中の確定を再現する。"""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Barrier
from uuid import UUID

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from tsugite_db.models import Inquiry
from tsugite_db.session import engine

from packages.backend.tests.conftest import contract_cache as contract_cache
from packages.backend.tests.conftest import portal as portal
from tests.recovery.contracts import states
from tests.support.board_transactions import fail_audit_commit
from tests.support.catalog import headers


def second_admin(api, admin):
    email = "board-admin@example.test"
    account = (
        api.post(
            "/api/members",
            headers=admin,
            json={"email": email, "full_name": "受付 担当", "project": "supply"},
        )
        .raise_for_status()
        .json()
    )
    api.put(
        f"/api/members/{account['subject']}/admin-role", headers=admin, json={"admin": True}
    ).raise_for_status()
    return email


def submit_question(api, user, number):
    key = UUID(int=number).hex
    api.post(
        "/api/inquiries", headers=user, json={"inquiry_id": key, "question": f"質問{number}"}
    ).raise_for_status()
    return key


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("different", marks=pytest.mark.case_detail("異なる回答の競合と再送を拒否する")),
        pytest.param("same", marks=pytest.mark.case_detail("同じ回答の競合後に保存結果を読み戻せる")),
    ],
)
def test_concurrent_replies(portal, monkeypatch, case):
    """同じ版を読んだ二人の回答のうち一件だけを保存し、再送後も本文・日時・版を保持する。"""
    trace = states(f"inquiryrace.{case}Test")
    admin, user = headers(portal, "admin"), headers(portal, "consumer")
    peer = headers(portal, second_admin(portal, admin))
    key = submit_question(portal, user, 1)
    url = f"/api/inquiries/{key}/reply"
    answers = ["先行回答", "別の回答" if case == "different" else "先行回答"]
    people = [admin, peer]
    barrier = Barrier(2, timeout=10)
    observed = []
    original = Session.get

    def read(db, entity, identity, **kwargs):
        row = original(db, entity, identity, **kwargs)
        if entity is Inquiry and identity == key:
            observed.append((db, row.revision))
            barrier.wait()
        return row

    def reply(i):
        return portal.put(url, headers=people[i], json={"answer": answers[i]})

    with fail_audit_commit("inquiry.reply"):
        assert reply(0).status_code == 409
    with Session(engine()) as db:
        row = db.get_one(Inquiry, key)
        assert (row.answer, row.answered_at, row.revision) == (None, None, 1)
    assert portal.get("/api/audit?action=inquiry.reply", headers=admin).raise_for_status().json() == []

    with monkeypatch.context() as patch, ThreadPoolExecutor(2) as pool:
        patch.setattr(Session, "get", read)
        futures = [pool.submit(reply, i) for i in range(2)]
        replies = [future.result() for future in futures]
    assert len({db for db, _ in observed}) == 2 and [rev for _, rev in observed] == [1, 1]
    codes = [r.status_code for r in replies]
    assert sorted(codes) == [trace[3]["status"], trace[4]["status"]]
    winner = codes.index(200)
    saved = replies[winner].json()
    assert saved["inquiry_id"] == key and saved["answer"] == answers[winner]
    retry = reply(1 - winner)
    assert retry.status_code == trace[-1]["status"], "[inquiry-retry]"
    if retry.is_success:
        assert retry.json() == saved
    assert reply(winner).raise_for_status().json() == saved
    (audit,) = portal.get("/api/audit?action=inquiry.reply", headers=admin).raise_for_status().json()
    actor = portal.get("/api/me", headers=people[winner]).raise_for_status().json()["subject"]
    assert (audit["actor"], audit["detail"]) == (actor, key)
    assert portal.put(url, headers=user, json={"answer": "第三者の回答"}).status_code == 403
    with Session(engine()) as db:
        row = db.scalars(select(Inquiry)).one()
        assert row.answer == saved["answer"] and row.revision == 1 + trace[-1]["commits"]
        assert row.answered_at.replace(tzinfo=UTC) == datetime.fromisoformat(saved["answered_at"])


def test_board_snapshot(portal):
    """未回答の取得中に独立した接続で回答を確定しても、受付番号は取得時点の片方の列にだけ現れる。"""
    trace = states("inquiryrace.snapshotTest")
    user, admin = headers(portal, "consumer"), headers(portal, "admin")
    first = submit_question(portal, user, 1)
    submit_question(portal, user, 2)
    with engine().connect() as db:
        db.exec_driver_sql("PRAGMA journal_mode=WAL")
    reads = []

    def after_read(conn, cursor, statement, params, context, many):
        if statement.lstrip().upper().startswith("SELECT") and "FROM inquiries" in statement:
            reads.append(statement)
            if len(reads) == 1:
                with engine().begin() as writer:
                    writer.execute(
                        Inquiry.__table__.update()
                        .where(Inquiry.id == first)
                        .values(answer="先行回答", answered_at=datetime.now(UTC), revision=2)
                    )

    def board():
        return (
            portal.get("/api/inquiry-board", headers=admin, params={"incoming": True})
            .raise_for_status()
            .json()
        )

    def check(page, state):
        for lane, field in (("unanswered", "pending"), ("answered", "done")):
            assert sorted(int(r["inquiry_id"], 16) for r in page[lane]) == state[field]["#set"]

    event.listen(engine(), "after_cursor_execute", after_read)
    try:
        check(board(), trace[1])
    finally:
        event.remove(engine(), "after_cursor_execute", after_read)
    assert len(reads) == 1
    check(board(), trace[-1])
