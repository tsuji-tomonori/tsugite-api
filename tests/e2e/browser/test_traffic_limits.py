"""提供者が画面で共有送信枠を設定・解除できることを確認する。"""

from urllib.parse import urlsplit

from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_provider_changes_traffic_limits(portal_session: PortalSession) -> None:
    """共有送信枠の解除対象を確認し、取消時は入力と設定を保ち、確定時だけ一度解除する。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    _, url, _ = approved(api, owner, user)
    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    page.get_by_role("button", name="共有送信枠を確認").click()
    rate = page.locator("#rate-sandbox")
    group = page.locator("fieldset").filter(has=rate)
    rate.fill("5")
    group.get_by_label("同時に許す件数").fill("12")
    group.get_by_role("button", name="送信枠を保存").click()
    clear = group.get_by_role("button", name="送信枠を解除")
    expect(clear).to_be_visible()
    limits = {"sandbox": {"rate": 5, "burst": 12}}
    assert api.get(url + "/traffic-limits", headers=owner).json() == limits
    capture(group, "shared-traffic-limit", "提供者が検証環境の持続レートと集中件数を保存")

    writes: list[str] = []

    def track(request: Request) -> None:
        path = urlsplit(request.url).path
        if request.method == "PUT" and "/traffic-limits/" in path:
            writes.append(path)

    page.on("request", track)
    rate.fill("8")
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as cancelled:
        clear.press("Enter")
    assert cancelled.value.type == "confirm"
    message = cancelled.value.message
    assert "「在庫」の検証環境の共有送信枠を解除" in message
    assert "全プロジェクト" in message and "プロジェクト別の利用上限は変わりません" in message
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert writes == [], "[traffic-clear-cancel] 取消時に共有送信枠を更新した"
    expect(rate).to_have_value("8")
    assert api.get(url + "/traffic-limits", headers=owner).json() == limits

    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_event("dialog") as accepted:
        clear.click()
    assert accepted.value.message == message
    expect(clear).to_have_count(0)
    assert writes == [url + "/traffic-limits/sandbox"]
    assert api.get(url + "/traffic-limits", headers=owner).json() == {}
