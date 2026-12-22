"""自分の問い合わせの受付番号から回答の状態と確認操作を追えるかを確かめる。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            1280, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅のライト表示")
        ),
        pytest.param(
            1280, "dark", id="desktop-dark", marks=pytest.mark.case_detail("通常幅のダーク表示")
        ),
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("スマートフォン幅のライト表示"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("スマートフォン幅のダーク表示")
        ),
    ],
)
def test_own_inquiry_receipt_status(portal_session: PortalSession, width: int, mode: str) -> None:
    """自分の一覧から同じ受付番号の回答をキー操作で開いて完了でき、他の利用者には表示しない。"""
    api, page, capture = portal_session
    user, admin = (headers(api, role) for role in ("consumer", "admin"))
    key, other_key = ("1000000000000000000000000000001" + tail for tail in ("0", "1"))
    question, answer = "仕様の更新連絡はどこで確認できますか", "運営からの通知に掲載します。"
    for receipt, text in ((key, question), (other_key, "別の問い合わせ")):
        created = api.post(
            "/api/inquiries", headers=user, json={"inquiry_id": receipt, "question": text}
        )
        assert created.raise_for_status().json()["inquiry_id"] == receipt

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "問い合わせ")
    region = page.get_by_role("region", name="自分の問い合わせ", exact=True)
    table = region.get_by_role("table", name="自分の問い合わせ", exact=True)
    row, other = (table.get_by_role("row").filter(has_text=receipt) for receipt in (key, other_key))
    expect(row.get_by_text("回答待ち", exact=True)).to_be_visible()
    capture(page, "inquiry-unanswered", "受付番号に回答待ちを表示")
    replied = api.put("/api/inquiries/" + key + "/reply", headers=admin, json={"answer": answer})
    assert replied.raise_for_status().json()["awaiting_confirmation"]
    page.reload()
    expect(row.get_by_text(answer, exact=True)).to_be_visible(timeout=30_000)
    expect(row.get_by_text("利用者確認待ち", exact=True), "[inquiry-receipt-status]").to_be_visible()
    expect(other.get_by_text("回答待ち", exact=True)).to_be_visible()
    capture(page, "inquiry-awaiting", "同じ受付番号で、回答と利用者確認待ちを区別")

    target = row.get_by_role("link", name="問い合わせの詳細・受付番号 " + key, exact=True)
    expect(target, "[inquiry-receipt-link]").to_have_attribute("href", "#/tasks/INQ-" + key)
    region.focus()
    # 各受付のタスク直リンクが先で、一覧内表示はその次。追加操作で直リンクを飛ばさない。
    for receipt_row in table.get_by_role("row").all()[1:]:
        direct = receipt_row.get_by_role("link", name="問い合わせの詳細・受付番号")
        inline = receipt_row.get_by_role("button", name="一覧内で表示・受付番号")
        page.keyboard.press("Tab")
        expect(direct).to_be_focused()
        if target.evaluate("anchor => anchor === document.activeElement"):
            break
        page.keyboard.press("Tab")
        expect(inline).to_be_focused()
    expect(target).to_be_focused()
    capture(page, "inquiry-link-focus", "キーボードで確認する受付番号を選択")
    page.keyboard.press("Enter")
    detail = page.get_by_role("region", name="タスク詳細")
    expect(detail.get_by_text("受付番号 " + key, exact=True)).to_be_visible()
    expect(detail.get_by_text(answer, exact=True)).to_be_visible()
    confirm = detail.get_by_role("button", name="回答を確認して完了", exact=True)
    expect(confirm).to_be_visible()
    capture(page, "inquiry-confirmation", "同じ受付番号の詳細に本人だけが確認操作を持つ")

    browser = page.context.browser
    assert browser
    with browser.new_context(viewport={"width": width, "height": 844}) as visitor:
        colleague = visitor.new_page()
        open_portal(api, colleague, "提供チーム")
        navigate(colleague, "問い合わせ")
        expect(colleague.get_by_text("問い合わせはありません。", exact=True)).to_be_visible()
        with colleague.expect_response("**/api/tasks/INQ-" + key + "?*") as denied:
            colleague.goto(page.url)
        assert denied.value.status == 404
        expect(colleague.get_by_text("タスクが見つからないか、閲覧権限がありません。")).to_be_visible()
        expect(colleague.get_by_text(answer, exact=True)).to_have_count(0)
        expect(colleague.get_by_role("button", name="回答を確認して完了")).to_have_count(0)

    with page.expect_response("**/api/inquiries/" + key + "/confirmation") as confirmation:
        confirm.press("Enter")
    confirmed = confirmation.value.json()
    assert confirmation.value.ok and confirmed["inquiry_id"] == key
    assert not confirmed["awaiting_confirmation"]
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/tasks")
    page.go_back()
    expect(row.get_by_text("完了", exact=True), "[inquiry-receipt-completed]").to_be_visible()
    expect(row.get_by_text(answer, exact=True)).to_be_visible()
    expect(other.get_by_text("回答待ち", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(page, "inquiry-completed", "確認後に戻ると同じ受付番号は完了し、別の問い合わせは回答待ち")
