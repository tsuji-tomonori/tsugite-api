"""ユーザー管理で、氏名ではなく選んだアカウントに管理者権限が付くことを確認する。"""

from playwright.sync_api import Locator, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_first_admin_grant_preserves_existing_account(portal_session: PortalSession) -> None:
    """初回の権限付与で旧管理者を残し、同名の別アカウントではなく対象だけを変更する。"""
    api, page, capture = portal_session
    for actor in ("provider", "consumer"):
        api.patch(
            "/api/me/profile",
            headers=headers(api, actor),
            json={"revision": 0, "full_name": "同じ氏名の利用者"},
        ).raise_for_status()

    open_portal(api, page, "管理者")
    page.on("dialog", lambda dialog: dialog.accept())
    navigate(page, "ユーザー管理")

    def row(username: str) -> Locator:
        return (
            page.get_by_role("table", name="登録ユーザー")
            .get_by_role("row")
            .filter(has=page.get_by_role("rowheader", name=username, exact=True))
        )

    for actor in ("provider", "consumer"):
        expect(row(actor).get_by_role("cell", name="同じ氏名の利用者", exact=True)).to_be_visible()
        expect(row(actor).get_by_role("cell", name="なし", exact=True)).to_be_visible()
    expect(row("admin").get_by_role("cell", name="あり", exact=True)).to_be_visible()
    capture(page, "admin-handover-before", "同じ氏名のアカウントをユーザー名で区別")

    row("provider").get_by_role("link", name="権限・アカウントの詳細", exact=True).click()
    expect(page.get_by_role("heading", name="provider", exact=True)).to_be_visible()
    page.get_by_role("button", name="管理者権限を付与", exact=True).click()
    expect(
        page.get_by_text("管理者権限　あり", exact=True), "[handover-shows-selected-account-role]"
    ).to_be_visible()
    capture(page, "admin-handover-selected", "選んだアカウントにだけ管理者権限を付与")
    navigate(page, "ユーザー管理")
    expect(row("provider").get_by_role("cell", name="あり", exact=True)).to_be_visible()
    expect(row("admin").get_by_role("cell", name="あり", exact=True)).to_be_visible()
    expect(row("consumer").get_by_role("cell", name="なし", exact=True)).to_be_visible()
    capture(page, "admin-handover-after", "元の管理者を残し、同名の別アカウントは変更しない")
