"""既存の停止操作が対象を説明し、確認の取消では何も変更しないことを確かめる。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Page, Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate, open_product_page

__all__ = ["portal_session"]


def dismiss(page: Page, button: Locator, target: str) -> None:
    """既存の確認を取消し、操作対象と未完了の表示を確認する。"""
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as confirm:
        button.click()
    assert confirm.value.type == "confirm" and target in confirm.value.message
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(button).to_be_enabled()


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390pxの明色で停止の影響と取消を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("390pxの暗色で停止の影響と取消を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440pxの明色で停止の影響と取消を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("1440pxの暗色で停止の影響と取消を確認する。"),
        ),
    ),
)
def test_stop_scope_before_confirmation(portal_session: PortalSession, width: int, theme: str) -> None:
    """管理者のAPI停止と担当リーダーの組織停止を区別し、双方の取消で保存・通知しない。"""
    api, admin_page, capture = portal_session
    admin, provider, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    _, asset, _ = approved(api, provider, user)
    for key, name, kind, parent in (
        ("operations", "保守部", "department", ""),
        ("finance", "会計連携", "project", "operations"),
        ("separate", "別の開発", "project", ""),
    ):
        api.put(
            "/api/workspace/units/" + key,
            headers=admin,
            json={"name": name, "kind": kind, "parent": parent},
        ).raise_for_status()
    for key in ("operations", "finance"):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": "consumer", "unit_id": key, "leader": True},
        ).raise_for_status()
    me = api.get("/api/me", headers=user).raise_for_status().json()
    assert not me["admin"] and set(me["leads"]) == {"operations", "finance"}

    def observe(page: Page) -> list[tuple[str, str]]:
        requests = []

        def write(outgoing: Request) -> None:
            path = urlsplit(outgoing.url).path
            if path.startswith("/api/") and outgoing.method in ("PUT", "POST", "PATCH", "DELETE"):
                requests.append((outgoing.method, path))

        page.on("request", write)
        return requests

    viewport = {"width": width, "height": 940}
    admin_page.set_viewport_size(viewport)
    open_portal(api, admin_page, "管理者")
    admin_page.get_by_label("表示モード").select_option(theme)
    expect(admin_page.locator("html")).to_have_attribute("data-mode", theme)
    admin_writes = observe(admin_page)
    navigate(admin_page, "APIカタログ")
    admin_page.get_by_role("link", name="在庫", exact=True).click()
    open_product_page(admin_page, "アクセス制御")
    panel = admin_page.get_by_role("group", name="呼び出しの停止・再開")
    expect(panel).to_contain_text("このAPIの版を呼び出す、全環境のすべての利用者")
    expect(panel).to_contain_text("掲載状態や個別の利用権は変更せず、通知も送信しません。")
    capture(admin_page, "api-before-stop", "APIの版全体への一時停止の影響")
    stop_api = panel.get_by_role("button", name="APIへのアクセスを一時停止")
    stop_api.click()
    confirmation = admin_page.get_by_role("dialog", name="APIへのアクセスを一時停止しますか？")
    expect(confirmation).to_contain_text("対象：在庫")
    reason = confirmation.get_by_label("停止理由")
    reason.fill("合成の商品保守")
    confirmation.get_by_role("button", name="キャンセル", exact=True).click()
    expect(confirmation).to_have_count(0)
    stop_api.click()
    expect(reason).to_have_value("合成の商品保守")
    confirmation.get_by_role("button", name="キャンセル", exact=True).click()
    assert not admin_writes
    listing = api.get(asset, headers=admin).raise_for_status().json()
    assert not listing["suspended"] and listing["published"]

    browser = admin_page.context.browser
    assert browser is not None
    leader = browser.new_page(viewport=viewport)
    try:
        open_portal(api, leader, "利用チーム")
        leader.get_by_label("表示モード").select_option(theme)
        expect(leader.locator("html")).to_have_attribute("data-mode", theme)
        leader_writes = observe(leader)
        for label, name, detail in (
            ("プロジェクト", "会計連携", "このプロジェクトのAPI呼び出し"),
            ("部署", "保守部", "兼務先での呼び出しにも影響することがあります。"),
        ):
            navigate(leader, label)
            leader.get_by_role("link", name=name, exact=True).click()
            settings = leader.get_by_role("region", name="利用設定", exact=True)
            expect(settings).to_contain_text(detail)
            expect(settings).to_contain_text("対象内の定期処理にも影響します。")
            expect(settings).to_contain_text("別の部署・プロジェクトの設定は変更しません。")
            capture(leader, "org-before-stop-" + label, "担当リーダーが既存確認の手前で確認する影響")
            stop = settings.get_by_role("button", name="利用を停止")
            if label == "プロジェクト":
                stop.click()
                dialog = leader.get_by_role("dialog", name="プロジェクトの利用を停止")
                expect(dialog).to_contain_text(name)
                dialog.get_by_label("停止理由").fill("合成の組織保守")
                dialog.get_by_role("button", name="キャンセル", exact=True).click()
                stop.click()
                expect(dialog.get_by_label("停止理由")).to_have_value("合成の組織保守")
                dialog.get_by_role("button", name="キャンセル", exact=True).click()
            else:
                settings.get_by_label("停止理由").fill("合成の組織保守")
                dismiss(leader, stop, name)
                expect(settings.get_by_label("停止理由")).to_have_value("合成の組織保守")
        assert not leader_writes
    finally:
        leader.close()
    tree = api.get("/api/workspace", headers=admin).raise_for_status().json()["units"]
    assert {
        row["id"]: row["stopped"] for row in tree if row["id"] in {"operations", "finance", "separate"}
    } == {"operations": False, "finance": False, "separate": False}
