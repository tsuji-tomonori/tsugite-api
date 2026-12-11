"""問い合わせへの回答が、応答の途切れた後も同じ受付番号に一度だけ確定することを調べる。"""

import re

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    "saved",
    [
        pytest.param(False, id="before-save", marks=pytest.mark.case_detail("最初の送信が届かない")),
        pytest.param(True, id="after-save", marks=pytest.mark.case_detail("保存後の応答だけを失う")),
    ],
)
def test_retry_inquiry_answer(portal_session: PortalSession, saved: bool) -> None:
    """通信失敗後も本文を保持し、同じ受付番号へ再送すると回答と監査を一度だけ保存する。"""
    api, page, capture = portal_session
    user, admin = (headers(api, role) for role in ("consumer", "admin"))
    inquiry_id = "10000000000000000000000000000004"
    question = "申請できる環境を教えてください"
    answer = "先に検証環境で動作を確認してください。"
    api.post(
        "/api/inquiries", headers=user, json={"inquiry_id": inquiry_id, "question": question}
    ).raise_for_status()
    open_portal(api, page, "管理者")
    navigate(page, "自分の対応待ち")
    page.get_by_label("審査タスクの表示").select_option("all")
    pending = page.get_by_role("region", name="要対応", exact=True)
    pending.get_by_role("button", name=re.compile(question)).click()
    detail = page.get_by_role("region", name="タスク詳細")
    field = detail.get_by_label("回答", exact=False)
    send = detail.get_by_role("button", name="回答を送信", exact=True)
    endpoint = f"/api/inquiries/{inquiry_id}/reply"

    def interrupt(route: Route) -> None:
        """ローカルで一度目の要求または確定応答だけを失う。"""
        assert route.request.method == "PUT"
        assert route.request.post_data_json == {"answer": answer}
        if saved:
            assert route.fetch().ok
        route.abort("failed")

    page.route("**" + endpoint, interrupt, times=1)
    field.fill(answer)
    send.press("Enter")
    expect(detail.get_by_role("alert")).to_have_text("APIから応答を取得できませんでした")
    expect(field, "[inquiry-retry-draft]").to_have_value(answer)
    expect(detail).to_contain_text(inquiry_id)
    capture(page, "answer-kept", "通信が途切れても同じ受付番号と入力した回答を表示")
    first = api.get("/api/inquiries", headers=user).raise_for_status().json()
    assert [row["inquiry_id"] for row in first] == [inquiry_id]
    assert first[0]["answer"] == (answer if saved else None)
    with page.expect_response(lambda response: response.url.endswith(endpoint)) as retried:
        send.press("Enter")
    confirmed = retried.value
    assert confirmed.ok and confirmed.request.post_data_json == {"answer": answer}
    row = confirmed.json()
    assert row["inquiry_id"] == inquiry_id
    assert row["answer"] == answer and row["awaiting_confirmation"] and row["answered_at"]
    if saved:
        assert row["answered_at"] == first[0]["answered_at"]
    waiting = page.get_by_role("region", name="利用者確認待ち")
    waiting.get_by_role("button", name=re.compile(question)).click()
    expect(detail.get_by_text(answer, exact=True), "[inquiry-retry-answer-visible]").to_be_visible()
    expect(pending.get_by_role("button", name=re.compile(question))).to_have_count(0)
    audits = (
        api.get("/api/audit", headers=admin, params={"action": "inquiry.reply"})
        .raise_for_status()
        .json()
    )
    assert [(entry["actor"], entry["detail"]) for entry in audits] == [("admin", inquiry_id)]
    capture(page, "answer-retried", "再送した同じ問い合わせは利用者確認待ちに一件だけ表示")


def test_inquiry_conflict_refreshes_task(portal_session: PortalSession) -> None:
    """先に確定した回答を上書きできず、競合の後にボードで確定済みの本文を確認できる。"""
    api, page, capture = portal_session
    user, admin = (headers(api, role) for role in ("consumer", "admin"))
    inquiry_id = "10000000000000000000000000000005"
    question = "利用申請の承認担当は誰ですか"
    api.post(
        "/api/inquiries", headers=user, json={"inquiry_id": inquiry_id, "question": question}
    ).raise_for_status()
    open_portal(api, page, "管理者")
    navigate(page, "自分の対応待ち")
    page.get_by_label("審査タスクの表示").select_option("all")
    pending = page.get_by_role("region", name="要対応", exact=True)
    pending.get_by_role("button", name=re.compile(question)).click()
    detail = page.get_by_role("region", name="タスク詳細")
    field = detail.get_by_label("回答", exact=False)
    field.fill("管理者に問い合わせてください。")
    endpoint = f"/api/inquiries/{inquiry_id}/reply"
    saved_answer = "申請先のプロジェクトで確認してください。"
    original = api.put(endpoint, headers=admin, json={"answer": saved_answer}).raise_for_status().json()
    with page.expect_response(lambda response: response.url.endswith(endpoint)) as conflicts:
        detail.get_by_role("button", name="回答を送信", exact=True).press("Enter")
    assert conflicts.value.status == 409
    expect(
        page.get_by_text("すでに回答済みです　最新のタスクを表示しました。", exact=True),
        "[inquiry-conflict-refreshed]",
    ).to_be_visible()
    expect(pending.get_by_role("button", name=re.compile(question))).to_have_count(0)
    waiting = page.get_by_role("region", name="利用者確認待ち")
    waiting.get_by_role("button", name=re.compile(question)).click()
    expect(detail.get_by_text(saved_answer, exact=True)).to_be_visible()
    expect(field).to_have_count(0)
    listed = api.get("/api/inquiries", headers=user).raise_for_status().json()
    assert len(listed) == 1
    assert {key: listed[0][key] for key in ("inquiry_id", "answer", "answered_at")} == {
        key: original[key] for key in ("inquiry_id", "answer", "answered_at")
    }
    capture(page, "answer-conflict", "競合の後で先に確定した回答と同じ受付番号を確認")
