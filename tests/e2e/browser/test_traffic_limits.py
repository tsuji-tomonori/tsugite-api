"""提供者が画面で共有送信枠を設定・解除できることを確認する。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_provider_changes_traffic_limits(portal_session: PortalSession) -> None:
    """検証環境の持続レートと集中件数を保存・解除し、設定APIの結果と照合する。"""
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
    assert api.get(url + "/traffic-limits", headers=owner).json() == {
        "sandbox": {"rate": 5, "burst": 12}
    }
    capture(group, "shared-traffic-limit", "提供者が検証環境の持続レートと集中件数を保存")
    clear.click()
    expect(clear).to_have_count(0)
    assert api.get(url + "/traffic-limits", headers=owner).json() == {}
