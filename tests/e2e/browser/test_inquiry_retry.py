"""問い合わせへの回答が、応答の途切れた後も同じ受付番号に一度だけ確定することを調べる。"""

import re
from typing import Any

import pytest
from playwright.sync_api import Request, Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import choose_view, navigate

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


@pytest.mark.parametrize(
    ("width", "mode", "chat"),
    [
        pytest.param(
            1280,
            "light",
            False,
            id="desktop-light",
            marks=pytest.mark.case_detail("通常幅・明色の新規問い合わせで受付番号が欠ける"),
        ),
        pytest.param(
            390,
            "dark",
            False,
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色の新規問い合わせで受付番号が欠ける"),
        ),
        pytest.param(
            1280,
            "dark",
            True,
            id="desktop-dark",
            marks=pytest.mark.case_detail("通常幅・暗色のチャット引き継ぎで受付後に応答が途切れる"),
        ),
        pytest.param(
            390,
            "light",
            True,
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色のチャット引き継ぎで受付後に応答が途切れる"),
        ),
    ],
)
def test_retry_inquiry_submission(
    portal_session: PortalSession, width: int, mode: str, chat: bool
) -> None:
    """受付後の応答に不備があっても本文を保持し、同じ番号で再送して履歴は一件に保つ。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    question = "月面探査車の走行距離を取得できるAPIを探して"
    if chat:
        page.get_by_role("link", name="チャットで質問する").click()
        page.get_by_label("質問", exact=True).fill(question)
        page.get_by_role("button", name="質問を送信", exact=True).click()
        turn = page.locator("article.chat-turn").filter(has_text=question)
        send = turn.get_by_role("button", name="この質問を運営に送信")
        error = "APIから応答を取得できませんでした"
    else:
        navigate(page, "問い合わせ")
        page.get_by_role("link", name="新しい問い合わせ", exact=True).click()
        field = page.get_by_label("問い合わせ内容")
        field.fill(question)
        send = page.get_by_role("button", name="問い合わせを送信")
        error = "受付番号を確認できませんでした。同じ内容で再送してください。"

    def interrupt(route: Route) -> None:
        response = route.fetch()
        assert response.status == 201
        if chat:
            route.abort("failed")
        else:
            route.fulfill(status=201, json={})

    endpoint = "**/api/inquiries"
    page.route(endpoint, interrupt, times=1)
    with page.expect_request(endpoint) as first:
        send.press("Enter")
    expect(page.get_by_role("alert")).to_have_text(error)
    if chat:
        expect(turn.get_by_text(question, exact=True)).to_be_visible()
    else:
        expect(field).to_have_value(question)
    capture(page, "submission-kept", "応答の不備を知らせ、送信した本文を保持")
    with page.expect_response(endpoint) as retried:
        send.press("Enter")
    assert retried.value.status == 201
    assert first.value.post_data_json == retried.value.request.post_data_json
    key = first.value.post_data_json["inquiry_id"].replace("-", "")
    expect(page.get_by_role("status").filter(has_text="受付番号")).to_contain_text(key)
    if chat:
        page.get_by_role("link", name="自分の問い合わせ", exact=True).click()
    rows = page.get_by_role("row").filter(has_text=question)
    expect(rows).to_have_count(1)
    expect(rows.get_by_role("rowheader", name=key, exact=True)).to_be_visible()
    capture(page, "submission-retried", "再送前と同じ受付番号で履歴が一件だけ残る")


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("狭幅・明色の運営あて一覧")
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅・暗色の運営あて一覧")
        ),
        pytest.param(
            1440, "light", id="wide-light", marks=pytest.mark.case_detail("通常幅・明色の運営あて一覧")
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅・暗色の運営あて一覧")
        ),
    ],
)
def test_operations_inquiry_list_resolves_conflict(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """運営あて一覧で未回答を選ぶと、二重クリックを抑え、競合後に先に確定した回答を表示する。"""
    from tests.recovery.test_inquiries import second_admin, submit_question

    api, first, capture = portal_session
    owner, asker = (headers(api, actor) for actor in ("admin", "consumer"))
    peer_email = second_admin(api, owner)
    key, other_key = (submit_question(api, asker, number) for number in (11, 12))
    answer, draft = "承認担当の一覧をご確認ください。", "運営への連絡をお試しください。"
    endpoint = f"/api/inquiries/{key}/reply"
    path = str(api.base_url).rstrip("/") + endpoint
    browser = first.context.browser
    assert browser is not None
    viewport = {"width": width, "height": 844}
    first.set_viewport_size(viewport)
    open_portal(api, first, "管理者")

    def audits() -> list[dict[str, Any]]:
        return (
            api.get("/api/audit", headers=owner, params={"action": "inquiry.reply"})
            .raise_for_status()
            .json()
        )

    def sent(req: Request) -> bool:
        return req.url == path and req.method == "PUT"

    with browser.new_context(viewport=viewport, timezone_id="Asia/Tokyo") as session:
        peer = session.new_page()
        peer.goto(str(api.base_url))
        peer.get_by_text("追加したユーザーでログイン").click()
        peer.get_by_label("登録メールアドレス").fill(peer_email)
        with peer.expect_response("**/api/me") as peer_login:
            peer.get_by_role("button", name="このユーザーでログイン").click()
        identity = peer_login.value.json()
        assert identity["admin"] and identity["subject"] != "admin"
        for tab in (first, peer):
            tab.get_by_label("表示モード").select_option(mode)
            expect(tab.locator("html")).to_have_attribute("data-mode", mode)
            navigate(tab, "問い合わせ")
            choose_view(tab, "inquiry-scope", "incoming")
            expect(tab.get_by_role("table", name="運営への問い合わせ")).to_be_visible()

        row, stale = (tab.get_by_role("row").filter(has_text=key) for tab in (first, peer))
        for selected in (row, stale):
            expect(selected.get_by_role("rowheader", name=key, exact=True)).to_be_visible()
            expect(
                selected.get_by_text("未回答", exact=True), "[inquiry-list-unanswered]"
            ).to_be_visible()
            selected.get_by_text("回答する", exact=True).click()
        capture(first, "inquiry-list-pending", "運営一覧で未回答の受付番号と回答欄を表示")
        row.get_by_role("textbox", name="回答", exact=True).fill(answer)
        losing = stale.get_by_role("textbox", name="回答", exact=True)
        losing.fill(draft)
        send = row.get_by_role("button", name="回答を送信", exact=True)
        other_send = stale.get_by_role("button", name="回答を送信", exact=True)

        generic = "同時に更新されました。状態を再確認してください"
        peer.route(path, lambda route: route.fulfill(status=409, json={"detail": generic}), times=1)
        with peer.expect_response(lambda response: sent(response.request)) as unconfirmed:
            other_send.click()
        assert unconfirmed.value.status == 409
        expect(stale.get_by_role("alert")).to_have_text(generic)
        expect(losing).to_have_value(draft)
        expect(other_send).to_be_enabled()
        assert not audits()

        held: list[Route] = []
        sent_first: list[Request] = []
        first.on("request", lambda req: sent_first.append(req) if sent(req) else None)

        def hold_reply(route: Route) -> None:
            held.append(route)

        first.route(path, hold_reply, times=1)
        with first.expect_response(lambda response: sent(response.request)) as committed:
            with first.expect_request(sent):
                send.click()
            try:
                expect(send).to_have_attribute("aria-busy", "true")
                expect(send).to_be_disabled()
                bounds = send.bounding_box()
                assert bounds is not None and len(held) == 1
                first.mouse.dblclick(
                    bounds["x"] + bounds["width"] / 2, bounds["y"] + bounds["height"] / 2
                )
                assert len(sent_first) == 1 and not audits()
                capture(
                    first, "inquiry-list-busy", "同じボタンの二重クリックを受け付けない回答送信中の状態"
                )
            finally:
                if held:
                    held[0].continue_()
        assert committed.value.status == 200
        receipt = committed.value.json()
        assert (receipt["inquiry_id"], receipt["answer"]) == (key, answer)
        expect(row.get_by_text("利用者確認待ち", exact=True)).to_be_visible()
        expect(row.get_by_text(answer, exact=True)).to_be_visible()
        expect(stale.get_by_text("未回答", exact=True)).to_be_visible()
        expect(losing).to_have_value(draft)

        with peer.expect_response(lambda response: sent(response.request)) as conflict:
            other_send.click()
        assert conflict.value.status == 409
        expect(
            peer.get_by_text("すでに回答済みです。先に確定した回答を表示しました。", exact=True),
            "[inquiry-list-conflict-refreshed]",
        ).to_be_visible()
        expect(stale.get_by_text(answer, exact=True)).to_be_visible()
        expect(stale.get_by_text("利用者確認待ち", exact=True)).to_be_visible()
        expect(losing).to_have_count(0)
        expect(peer.get_by_role("row").filter(has_text=other_key).get_by_text("未回答")).to_be_visible()
        assert len(sent_first) == 1
        assert [(event["actor"], event["detail"]) for event in audits()] == [("admin", key)]
        recorded = api.get("/api/inquiries", headers=asker).raise_for_status().json()
        expected = next(item for item in recorded if item["inquiry_id"] == key)
        assert expected["answer"] == answer and expected["answered_at"] == receipt["answered_at"]
        assert all(
            tab.evaluate("document.documentElement.scrollWidth === innerWidth") for tab in (first, peer)
        )
        capture(peer, "inquiry-list-conflict", "同じ受付番号に先に確定した回答だけを表示")
