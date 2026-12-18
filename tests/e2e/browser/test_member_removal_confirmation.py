"""名簿の削除確認で個人トークンへの影響を案内し、取消時に利用者を残す。"""

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で削除を取り消す。"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅の暗色で削除を取り消す。")
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で削除を取り消す。"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅の暗色で削除を取り消す。")
        ),
    ],
)
def test_member_removal_warns_about_issued_tokens(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """削除対象・ログイン・既発行の個人トークンへの影響を確認し、取り消した利用者を残す。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "ユーザー管理")
    user = page.get_by_role("rowheader", name="provider", exact=True)
    row = page.get_by_role("row").filter(has=user)
    row.get_by_role("link", name="権限・アカウントの詳細").click()
    removal = page.get_by_role("button", name="削除", exact=True)
    expect(removal).to_be_visible()
    location = page.url
    capture(page, "member-remove-before", "名簿で選択した利用者の管理画面")
    deletions: list[str] = []

    def observe(request: Request) -> None:
        if request.method == "DELETE" and "/api/members/" in request.url:
            deletions.append(request.url)

    page.on("request", observe)
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as confirmation:
        removal.press("Enter")
    message = confirmation.value.message
    assert "provider を削除してログインを停止しますか？" in message
    assert "発行済みの個人トークンも使えなくなります。" in message, "[member-removal-token-warning]"
    assert "既存の利用権は復元されません" in message
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(page).to_have_url(location)
    expect(removal).to_be_focused()
    page.go_back()
    expect(row).to_have_count(1)
    assert not deletions
    capture(page, "member-remove-cancelled", "削除を取り消すと対象者が名簿に残る")
