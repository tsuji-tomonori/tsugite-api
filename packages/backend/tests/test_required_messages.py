"""通知の個人別既読と問い合わせの受付・回答履歴を受信者の視点から検証する。"""

from uuid import UUID, uuid4

import pytest

from tests.support.catalog import approved, headers


def test_independent_notification_counts(portal):
    """同じ所属先の二人が通知を受け、一人が複数回開いても既読件数は本人の一件分だけ変わる。"""
    admin = headers(portal, "admin")
    recipients = [headers(portal, persona) for persona in ("consumer", "provider")]
    project = "notice-team"
    created = portal.put(
        f"/api/workspace/units/{project}",
        headers=admin,
        json={"kind": "project", "name": "連絡用"},
    )
    assert created.status_code == 200
    for recipient in recipients:
        subject = portal.get("/api/me", headers=recipient).json()["subject"]
        added = portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": project},
        )
        assert added.status_code == 200

    def unread(recipient):
        return portal.get("/api/notifications/count", headers=recipient).json()["unread"]

    before = [unread(recipient) for recipient in recipients]
    message = {"title": "稼働日の変更", "body": "来週は月曜日から利用できます。", "project": project}
    sent = portal.post("/api/notifications", headers=admin, json=message)
    assert sent.status_code == 201
    notice_id = sent.json()["id"]
    for index, recipient in enumerate(recipients):
        inbox = portal.get("/api/notifications", headers=recipient).json()
        assert inbox["unread"] == before[index] + 1
        notice = next(item for item in inbox["items"] if item["id"] == notice_id)
        assert notice["unread"] and all(notice[key] == value for key, value in message.items())
    for _ in range(2):
        read = portal.put(f"/api/notifications/{notice_id}/read", headers=recipients[0])
        assert read.status_code == 200 and read.json()["read"]
        assert unread(recipients[0]) == before[0]
        assert unread(recipients[1]) == before[1] + 1
    for recipient in recipients:
        later = portal.get("/api/notifications", headers=recipient, params={"offset": 30}).json()
        assert later["total"] == 1 and later["items"] == []


@pytest.mark.parametrize(
    "question, answer",
    [
        pytest.param(
            "質問",
            "回答",
            id="minimum",
            marks=pytest.mark.case_detail("本文と回答が最短の二文字でも同じ受付に記録される"),
        ),
        pytest.param(
            "問" * 2000,
            "答" * 2000,
            id="maximum",
            marks=pytest.mark.case_detail("本文と回答が各二千文字でも全文を保持する"),
        ),
    ],
)
def test_retry_and_reply_in_inquiry_history(portal, question, answer):
    """問い合わせを同じ受付番号で再送すると一件だけ残り、運営の回答は本人の履歴に反映される。"""
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    inquiry_id = str(uuid4())
    submission = {"inquiry_id": inquiry_id, "question": question}
    receipts = []
    for _ in range(2):
        response = portal.post("/api/inquiries", headers=user, json=submission)
        assert response.status_code == 201
        record = response.json()
        receipts.append(record["inquiry_id"])
        assert UUID(record["inquiry_id"]) == UUID(inquiry_id) and record["question"] == question
        assert record["answer"] is None and record["answered_at"] is None
    assert receipts[0] == receipts[1]
    inbox = portal.get("/api/inquiries", headers=admin, params={"incoming": True})
    assert sum(record["inquiry_id"] == receipts[0] for record in inbox.json()) == 1
    reply = portal.put(f"/api/inquiries/{inquiry_id}/reply", headers=admin, json={"answer": answer})
    assert reply.status_code == 200
    assert reply.json()["answer"] == answer and reply.json()["answered_at"]
    history = portal.get("/api/inquiries", headers=user).json()
    matching = [record for record in history if record["inquiry_id"] == receipts[0]]
    assert len(matching) == 1
    assert matching[0]["question"] == question and matching[0]["answer"] == answer
    assert matching[0]["answered_at"]


def test_invalid_inquiry_does_not_consume_receipt(portal):
    """短すぎる問い合わせを訂正すると、元の受付番号で送信し直せる。"""
    user = headers(portal, "consumer")
    submission = {"inquiry_id": str(uuid4()), "question": "問"}
    invalid = portal.post("/api/inquiries", headers=user, json=submission)
    assert invalid.status_code == 422
    assert any(item["loc"][-1] == "question" for item in invalid.json()["detail"])
    submission["question"] = "申請方法を教えてください。"
    accepted = portal.post("/api/inquiries", headers=user, json=submission)
    assert accepted.status_code == 201 and UUID(accepted.json()["inquiry_id"]) == UUID(
        submission["inquiry_id"]
    )


def test_receipt_reuse_and_answer_retry(portal):
    """異なる質問を同じ受付番号に送っても元の質問を保持し、運営はその受付に回答できる。"""
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    submission = {"inquiry_id": str(uuid4()), "question": "申請した商品はいつ使えますか。"}
    accepted = portal.post("/api/inquiries", headers=user, json=submission)
    assert accepted.status_code == 201
    receipt = accepted.json()["inquiry_id"]
    conflict = portal.post(
        "/api/inquiries",
        headers=user,
        json={**submission, "question": "回答方法も教えてください。"},
    )
    assert conflict.status_code == 409 and conflict.json()["detail"]
    reply_url = f"/api/inquiries/{receipt}/reply"
    missing = portal.put(
        f"/api/inquiries/{uuid4()}/reply", headers=admin, json={"answer": "準備中です。"}
    )
    assert missing.status_code == 404 and missing.json()["detail"]
    response = portal.put(reply_url, headers=admin, json={"answer": "承認後に使用できます。"})
    assert response.status_code == 200 and response.json()["question"] == submission["question"]
    history = portal.get("/api/inquiries", headers=user, params={"offset": 1}).json()
    assert not any(item["inquiry_id"] == receipt for item in history)


def test_inquiry_history_separates_requesters(portal):
    """二人が別々に相談すると各自の履歴には本人の受付だけが載り、管理者は双方を確認できる。"""
    people = [headers(portal, role) for role in ("provider", "consumer")]
    admin = headers(portal, "admin")
    ids = []
    for actor, question in zip(
        people, ("公開日を教えてください。", "申請日を教えてください。"), strict=True
    ):
        response = portal.post(
            "/api/inquiries",
            headers=actor,
            json={"inquiry_id": str(uuid4()), "question": question},
        )
        assert response.status_code == 201
        ids.append(response.json()["inquiry_id"])
    for actor, receipt in zip(people, ids, strict=True):
        own = portal.get("/api/inquiries", headers=actor).json()
        assert [row["inquiry_id"] for row in own] == [receipt]
    incoming = portal.get("/api/inquiries", headers=admin, params={"incoming": True}).json()
    assert set(ids) == {row["inquiry_id"] for row in incoming}


def test_response_retry_after_an_inquiry_has_been_answered(portal):
    """受付の確認が回答後になった場合も、同じ本文の再送は既存の回答を保持する。"""
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    payload = {"inquiry_id": str(uuid4()), "question": "申請環境を変更できますか。"}
    submitted = portal.post("/api/inquiries", headers=user, json=payload)
    assert submitted.status_code == 201
    receipt = submitted.json()["inquiry_id"]
    answered = portal.put(
        f"/api/inquiries/{receipt}/reply", headers=admin, json={"answer": "環境別に申請してください。"}
    )
    assert answered.status_code == 200
    conflict = portal.put(f"/api/inquiries/{receipt}/reply", headers=admin, json={"answer": "別の回答"})
    assert conflict.status_code == 409
    assert conflict.json()["detail"] == "すでに回答済みです"
    retried = portal.post("/api/inquiries", headers=user, json=payload)
    assert retried.status_code == 201 and retried.json()["inquiry_id"] == receipt
    assert (
        retried.json()["question"] == payload["question"]
        and retried.json()["answer"] == answered.json()["answer"]
    )
    own = portal.get("/api/inquiries", headers=user).json()
    assert [item["inquiry_id"] for item in own] == [receipt]


def test_blank_question_and_reply_leave_history_unchanged(portal):
    """空白だけの問い合わせ・回答は本文として受理せず、利用者が本文を書き直すまでは履歴を変えない。"""
    user = headers(portal, "consumer")
    admin = headers(portal, "admin")
    receipt = str(uuid4())
    submission = {"inquiry_id": receipt, "question": "  \n  "}
    blank = portal.post("/api/inquiries", headers=user, json=submission)
    assert blank.status_code == 422 and blank.json()["detail"]
    assert portal.get("/api/inquiries", headers=user).json() == []
    question = "納期を確認する方法はありますか。"
    valid = portal.post("/api/inquiries", headers=user, json={**submission, "question": question})
    assert valid.status_code == 201
    empty_reply = portal.put(f"/api/inquiries/{receipt}/reply", headers=admin, json={"answer": "  \n  "})
    assert empty_reply.status_code == 422 and empty_reply.json()["detail"]
    records = portal.get("/api/inquiries", headers=user).json()
    assert len(records) == 1 and records[0]["question"] == question and records[0]["answer"] is None


def test_provider_notifies_an_applicant_project(portal):
    """提供者が申請元のプロジェクトに連絡すると、利用者は対象プロジェクトと提供者を確認して既読にできる。"""
    provider = headers(portal, "provider")
    user = headers(portal, "consumer")
    asset_id, _, _ = approved(portal, provider, user)
    sender = portal.get("/api/me", headers=provider).json()["subject"]
    content = {
        "project": "finance",
        "asset_id": asset_id,
        "title": "サービス更新",
        "body": "来月も同じURLで利用できます。",
    }
    posted = portal.post("/api/notifications", headers=provider, json=content)
    assert posted.status_code == 201
    notice_id = posted.json()["id"]
    inbox = portal.get("/api/notifications", headers=user).json()
    item = next(row for row in inbox["items"] if row["id"] == notice_id)
    assert item["project"] == "finance" and item["sender"] == sender
    assert item["title"] == content["title"] and item["body"] == content["body"] and item["unread"]
    read = portal.put(f"/api/notifications/{notice_id}/read", headers=user)
    assert read.status_code == 200 and read.json()["read"]


def test_inquiry_board_pages(portal):
    """同じ時刻の問い合わせも受付番号で順序を固定し、閲覧者ごとに各列のページを独立して取得する。"""
    from datetime import UTC, datetime
    from uuid import UUID

    from sqlalchemy.orm import Session
    from tsugite_db.models import Inquiry
    from tsugite_db.session import engine

    user, admin = headers(portal, "consumer"), headers(portal, "admin")
    stamp = datetime(2026, 1, 1, tzinfo=UTC)
    with Session(engine()) as db:
        for i in range(1, 47):
            db.add(
                Inquiry(
                    id=UUID(int=i).hex,
                    subject="provider" if i > 44 else "consumer",
                    question="開始日はいつですか",
                    at=stamp,
                    answer="本日からです" if i % 2 else None,
                    answered_at=stamp if i % 2 else None,
                )
            )
        db.commit()
    endpoint = "/api/inquiry-board"
    assert portal.get(endpoint, headers=user, params={"incoming": True}).status_code == 403
    assert portal.get(endpoint, headers=user, params={"open_offset": -1}).status_code == 422
    assert portal.get(endpoint, headers=user, params={"answered_offset": -1}).status_code == 422
    assert portal.get(endpoint).status_code == 401
    for token, incoming, last in ((user, False, 44), (admin, True, 46)):
        for open_offset, answered_offset in ((0, 0), (20, 0), (0, 20), (50, 50)):
            board = (
                portal.get(
                    endpoint,
                    headers=token,
                    params={
                        "incoming": incoming,
                        "open_offset": open_offset,
                        "answered_offset": answered_offset,
                    },
                )
                .raise_for_status()
                .json()
            )
            for column, start, offset in (
                ("unanswered", last, open_offset),
                ("answered", last - 1, answered_offset),
            ):
                assert [int(r["inquiry_id"], 16) for r in board[column]] == list(range(start, 0, -2))[
                    offset : offset + 21
                ]


def test_confirmation_pages(portal):
    """新しい完了履歴に埋もれた確認待ちを本人の初期ページに表示し、状態ごとの件数と順序を保つ。"""
    from datetime import UTC, datetime
    from uuid import UUID

    from sqlalchemy.orm import Session
    from tsugite_db.models import Inquiry
    from tsugite_db.session import engine

    user, admin = headers(portal, "consumer"), headers(portal, "admin")
    stamp = datetime(2026, 1, 1, tzinfo=UTC)
    with Session(engine()) as db:
        for i in range(1, 45):
            db.add(
                Inquiry(
                    id=UUID(int=i).hex,
                    at=stamp,
                    answered_at=stamp,
                    question=f"質問{i}",
                    answer="回答",
                    subject="provider" if i == 44 else "consumer",
                    awaiting_confirmation=True if i <= 21 or i == 44 else (False if i % 2 else None),
                )
            )
        db.commit()

    endpoint = "/api/inquiry-board"

    def page(wait, done, *, incoming=False):
        return (
            portal.get(
                endpoint,
                headers=admin if incoming else user,
                params={
                    "incoming": incoming,
                    "awaiting_offset": wait,
                    "completed_offset": done,
                },
            )
            .raise_for_status()
            .json()
        )

    def ids(board, lane):
        return [int(r["inquiry_id"], 16) for r in board[lane]]

    first = page(0, 0)
    assert first["awaiting_count"] == 21 and first["unanswered"] == []
    assert ids(first, "awaiting") == list(range(21, 0, -1))
    assert ids(first, "completed") == list(range(43, 22, -1))
    assert page(0, 20)["awaiting"] == first["awaiting"]
    assert ids(page(0, 20), "completed") == [23, 22]
    assert ids(page(20, 0), "awaiting") == [1]
    assert page(20, 0)["completed"] == first["completed"]
    assert page(60, 60) == {
        "unanswered": [],
        "completed": [],
        "awaiting": [],
        "awaiting_count": 21,
        "open_count": 0,
        "completed_count": 22,
    }
    assert page(0, 0, incoming=True)["awaiting_count"] == 22
    assert (
        portal.get(endpoint, headers=user, params={"incoming": True, "awaiting_offset": 0}).status_code
        == 403
    )
    for key in ("awaiting_offset", "completed_offset"):
        assert portal.get(endpoint, headers=user, params={key: -1}).status_code == 422
    portal.put(f"/api/inquiries/{UUID(int=1)}/confirmation", headers=user).raise_for_status()
    assert page(20, 20)["awaiting_count"] == 20 and ids(page(20, 20), "completed") == [23, 22, 1]


def test_global_notice_does_not_require_project_membership(portal, monkeypatch):
    """既存の全体通知は、通常のポータル利用者の所属や申請に依存しない。"""
    from app.core.auth import DEMO_GROUPS

    monkeypatch.setitem(DEMO_GROUPS, "unaffiliated-notice-fixture", [])
    people = [headers(portal, role) for role in ("unaffiliated-notice-fixture", "auditor", "consumer")]
    for person in people[:2]:
        assert portal.get("/api/me", headers=person).raise_for_status().json()["projects"] == []
    sent = portal.post(
        "/api/notifications",
        headers=headers(portal, "admin"),
        json={"title": "合成の全利用者向け周知", "body": "確認用の本文", "project": "*"},
    ).raise_for_status()
    notice_id = sent.json()["id"]

    def notice(person):
        response = portal.get("/api/notifications", headers=person).raise_for_status().json()
        return next(row for row in response["items"] if row["id"] == notice_id)

    assert all(notice(person)["unread"] and notice(person)["project"] == "*" for person in people)
    portal.put(f"/api/notifications/{notice_id}/read", headers=people[0]).raise_for_status()
    assert not notice(people[0])["unread"] and all(notice(person)["unread"] for person in people[1:])
