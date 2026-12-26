"""実受付を本人の履歴と運営の回答で照合する。"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import choose_view, navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


def opened_receipt(page: Page, key: str) -> Locator:
    """本人の現在ページで指定した受付を開く。"""
    table = page.get_by_role("table", name="自分の問い合わせ", exact=True)
    table.get_by_role("button", name="一覧内で表示・受付番号 " + key, exact=True).press("Enter")
    detail = page.get_by_role("region", name="問い合わせの詳細", exact=True)
    expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible()
    return detail


VIEWS = (
    pytest.param(390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色")),
    pytest.param(390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色")),
    pytest.param(1280, "light", id="standard-light", marks=pytest.mark.case_detail("1280pxの明色")),
    pytest.param(1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("1280pxの暗色")),
    pytest.param(1440, "light", id="wide-light", marks=pytest.mark.case_detail("1440pxの明色")),
    pytest.param(1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色")),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_inquiry_demo_receipt_and_answer(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """本人の旧受付、新規受付、運営回答を実APIと画面の両方で照合する。"""
    api, page, _ = portal_session
    path = "/api/inquiries"
    mine, other = (headers(api, role) for role in ("consumer", "provider"))
    previous = f"{11:032x}"
    stranger = f"{12:032x}"
    previous_question = "以前の合成相談：配送の利用条件を教えてください。"
    stranger_question = "別利用者だけの合成相談です。"
    old_title, new_title = "配送条件の確認", "仕様の更新通知"
    sender = "合成の送信者"
    api.patch(
        "/api/me/profile", headers=mine, json={"revision": 0, "full_name": sender}
    ).raise_for_status()
    question = "新しい合成相談：仕様の更新はどこで確認できますか。"
    answer = "合成回答：運営からの通知に掲載します。"
    for login, key, body in ((mine, previous, previous_question), (other, stranger, stranger_question)):
        data = {"inquiry_id": key, "question": body}
        if key == previous:
            data["title"] = old_title
        result = api.post(path, headers=login, json=data)
        assert result.status_code == 201 and result.json()["inquiry_id"] == key

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "問い合わせ")
    table = page.get_by_role("table", name="自分の問い合わせ", exact=True)
    detail = opened_receipt(page, previous)
    expect(detail.get_by_text(old_title, exact=True)).to_be_visible()
    expect(detail.get_by_text(previous_question, exact=True)).to_be_visible()
    expect(detail.get_by_text("回答待ち", exact=True)).to_be_visible()
    expect(page.get_by_text(stranger_question, exact=True)).to_have_count(0)
    expect(detail.get_by_role("heading", level=2)).to_be_focused()
    if width == 390:
        expect(table).to_be_hidden()
    else:
        expect(table).to_be_visible()
    capture_scene(request.node, page, 437, 18, "consumer", detail)
    detail.get_by_role("button", name="問い合わせ一覧に戻る", exact=True).press("Enter")
    page.get_by_role("link", name="新しい問い合わせ", exact=True).click()
    title_field = page.get_by_label("件名（任意）", exact=True)
    body_field = page.get_by_label("問い合わせ内容（必須）", exact=True)
    title_field.fill(new_title)
    title_field.press("Tab")
    expect(body_field).to_be_focused()
    expect(body_field).to_have_value("")
    capture_scene(request.node, page, 437, 21, "consumer", title_field)
    body_field.fill(question)
    with page.expect_response(
        lambda response: urlsplit(response.url).path == path and response.request.method == "POST"
    ) as submitted:
        page.get_by_role("button", name="問い合わせを送信", exact=True).press("Enter")
    accepted = submitted.value.json()
    key = accepted["inquiry_id"]
    assert submitted.value.status == 201 and accepted["own"] and accepted["question"] == question
    assert key not in (previous, stranger) and accepted["answer"] is None
    receipt = page.get_by_role("status").filter(has_text="問い合わせを受け付けました。受付番号 ")
    expect(receipt).to_contain_text(key)
    assert accepted["title"] == new_title
    expect(page).to_have_url(re.compile("scope=mine&offset=0&selected=" + key + "$"))
    if width != 390:
        expect(table.get_by_role("rowheader", name=previous, exact=True)).to_be_visible()
    expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible()
    expect(detail.get_by_text(new_title, exact=True)).to_be_visible()
    expect(detail.get_by_text(question, exact=True)).to_be_visible()
    expect(detail.get_by_text("回答待ち", exact=True)).to_be_visible()
    capture_scene(request.node, page, 437, 25, "consumer", detail)
    capture_image(
        request.node,
        f"inquiry-demo/{width}-{theme}",
        page,
        "inquiry-demo-selected",
        "新規受付と回答待ちを本人の詳細で確認",
    )

    browser = page.context.browser
    assert browser is not None
    with browser.new_context(viewport={"width": width, "height": 844}) as operation:
        admin = operation.new_page()
        open_portal(api, admin, "管理者")
        admin.get_by_label("表示モード").select_option(theme)
        expect(admin.locator("html")).to_have_attribute("data-mode", theme)
        navigate(admin, "問い合わせ")
        choose_view(admin, "inquiry-scope", "incoming")
        incoming = admin.get_by_role("table", name="運営への問い合わせ", exact=True)
        target = incoming.get_by_role("row").filter(has_text=key)
        expect(target.get_by_text(question, exact=True)).to_be_visible()
        expect(target.get_by_text("未回答", exact=True)).to_be_visible()
        target.get_by_role("button", name="運営あての受付を一覧内で表示 " + key, exact=True).press(
            "Enter"
        )
        chosen = admin.get_by_role("region", name="運営あての問い合わせの詳細", exact=True)
        reply_field = chosen.get_by_label("回答", exact=True)
        expect(reply_field).to_be_visible()
        expect(chosen.get_by_text("受付番号 " + key, exact=True)).to_be_visible()
        expect(chosen.get_by_text(sender, exact=True)).to_be_visible()
        expect(chosen.get_by_text(new_title, exact=True)).to_be_visible()
        expect(chosen.get_by_text("未回答", exact=True)).to_be_visible()
        if width == 390:
            expect(incoming).to_be_hidden()
        else:
            tab = admin.get_by_role("button", name="運営あて", exact=True)
            expect(tab).to_have_attribute("aria-pressed", "true")
            left, right = incoming.bounding_box(), chosen.bounding_box()
            assert left and right and left["x"] + left["width"] < right["x"], (
                f"[inquiry-incoming-layout] 受付一覧 {left} を詳細 {right} の左に並べる"
            )
        assert admin.evaluate("document.documentElement.scrollWidth === innerWidth")
        capture_scene(request.node, admin, 454, 0, "admin", chosen)
        reply_field.fill(answer)
        reply_path = f"{path}/{key}/reply"
        with admin.expect_response(
            lambda response: (
                urlsplit(response.url).path == reply_path and response.request.method == "PUT"
            )
        ) as replied:
            chosen.get_by_role("button", name="回答を送信", exact=True).press("Enter")
        assigned = replied.value.json()
        assert replied.value.ok and assigned["inquiry_id"] == key
        assert assigned["answer"] == answer and assigned["awaiting_confirmation"]
        expect(admin).to_have_url(re.compile("scope=incoming&offset=0&selected=" + key + "$"))
        expect(chosen.get_by_text(answer, exact=True)).to_be_visible()
        expect(chosen.get_by_text("利用者確認待ち", exact=True)).to_be_visible()
        expect(chosen.get_by_text(sender, exact=True)).to_be_visible()
        capture_scene(request.node, admin, 454, 5, "admin", chosen)

    page.reload()
    expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible(timeout=30_000)
    expect(detail.get_by_text(question, exact=True)).to_be_visible()
    expect(detail.get_by_text(answer, exact=True)).to_be_visible()
    expect(detail.get_by_text(new_title, exact=True)).to_be_visible()
    expect(detail.get_by_text(sender, exact=True)).to_have_count(0)
    expect(
        detail.get_by_text("利用者確認待ち", exact=True), "[demo-inquiry-answer-status]"
    ).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    records = {row["inquiry_id"]: row for row in api.get(path, headers=mine).raise_for_status().json()}
    assert set(records) == {previous, key}
    assert records[previous]["answer"] is None and records[previous]["question"] == previous_question
    assert records[key]["answer"] == answer and records[key]["awaiting_confirmation"]
    assert api.get(path, headers=other, params={"incoming": "true"}).status_code == 403
    unrelated = api.get(path, headers=other).raise_for_status().json()
    assert [row["inquiry_id"] for row in unrelated] == [stranger]
    assert unrelated[0]["answer"] is None
    capture_scene(request.node, page, 454, 8, "consumer", detail)
    capture_image(
        request.node,
        f"inquiry-demo/{width}-{theme}",
        page,
        "inquiry-demo-answered",
        "同じ受付の運営回答を本人の詳細で確認",
    )
