"""消えた属性値の詳細から元の一覧へ戻る。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_missing_attribute_returns_to_heading(portal_session: PortalSession) -> None:
    """表示中に消えた属性値の代わりに別の行を選ばず、元の一覧の見出しに戻る。"""
    api, page, capture = portal_session
    actor = headers(api, "admin")
    api.put(
        "/api/workspace/metadata/employment",
        headers=actor,
        json={"label": "雇用区分", "public_values": True},
    ).raise_for_status()
    for n in range(24):
        api.put(
            f"/api/workspace/units/value{n:02}",
            headers=actor,
            json={"kind": "employment", "name": f"区分{n:02}"},
        ).raise_for_status()
    open_portal(api, page, "管理者")
    navigate(page, "属性一覧")
    fields = page.get_by_role("table", name="メタデータ項目")
    fields.get_by_role("link", name="雇用区分", exact=True).press("Enter")
    table = page.get_by_role("table", name="雇用区分一覧", exact=True)
    page.get_by_role("button", name="名称（昇順）").press("Enter")
    page.get_by_role("link", name="次へ", exact=True).press("Enter")
    origin = "#/attributes/employment/page/2"
    full_url = str(api.base_url).rstrip("/") + "/" + origin
    expect(page).to_have_url(full_url)
    neighbor = table.get_by_role("link", name="区分07", exact=True)

    for width, mode, number in ((1440, "light", 9), (390, "dark", 8)):
        page.set_viewport_size({"width": width, "height": 844})
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        selected = table.get_by_role("link", name=f"区分{number:02}", exact=True)
        selected.press("Enter")
        expect(page.get_by_role("heading", name=f"区分{number:02}", exact=True)).to_be_visible()
        back = page.get_by_role("link", name="雇用区分一覧へ戻る", exact=True)
        expect(back).to_have_attribute("href", origin)
        capture(page, f"attribute-selected-{width}", "削除される前の属性値の詳細")
        api.delete(f"/api/workspace/units/value{number:02}", headers=actor).raise_for_status()
        with page.expect_response("**/api/workspace") as returned:
            if width == 1440:
                back.press("Enter")
            else:
                page.go_back()
        assert returned.value.ok
        assert f"value{number:02}" not in {unit["id"] for unit in returned.value.json()["units"]}
        expect(page).to_have_url(full_url)
        expect(table.locator("th[aria-sort]")).to_have_attribute("aria-sort", "descending")
        expect(selected).to_have_count(0)
        expect(neighbor).to_be_visible()
        expect(neighbor).not_to_be_focused()
        heading = page.get_by_role("heading", name="雇用区分の値一覧", level=1, exact=True)
        expect(heading, "[attribute-return-missing-row]").to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        capture(page, f"attribute-missing-{width}", "同じページの一覧見出しにフォーカスが戻る")
