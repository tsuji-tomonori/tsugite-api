"""高さが限られる提供一覧で、登録・検索を利用できるまま結果表を広く表示する。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.list_layout import visible_table_ratio

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    "width",
    [
        pytest.param(1250, id="minimum-wide", marks=pytest.mark.case_detail("切替が始まる1250px幅")),
        pytest.param(
            1366, id="short-desktop", marks=pytest.mark.case_detail("1366px幅の低いウィンドウ")
        ),
    ],
)
def test_inventory_table_visible_in_short_desktop(portal_session: PortalSession, width: int) -> None:
    """高さ572pxで検索条件を一行に表示し、結果表が画面高の70%以上を占める。"""
    api, page, capture = portal_session
    owner = headers(api, "provider")
    query = "合成の配送台帳"
    for index in range(12):
        publish(
            api,
            owner,
            {**FORM, "name": f"{query} {index:02d}", "slug": f"short-inventory-{index:02d}"},
        )
    page.set_viewport_size({"width": width, "height": 572})
    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    table = page.get_by_role("table", name="API一覧")
    expect(table.get_by_role("link")).to_have_count(12)
    assert page.evaluate("scrollY") == 0
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    ratio = visible_table_ratio(table)
    assert ratio >= 0.70, f"[inventory-short-area] {width}×572: {ratio:.6f} < 0.70"

    label = page.locator("#search-label")
    keyword = page.get_by_label("キーワードで検索", exact=True)
    search = page.get_by_role("button", name="検索", exact=True)
    registration = page.get_by_role("button", name="APIを登録", exact=True)
    environment = page.get_by_label("提供環境", exact=True)
    expect(label).to_be_visible()
    expect(environment).to_be_visible()
    controls = (
        registration,
        keyword,
        environment,
        page.locator("#filter-tag"),
        page.locator("#catalog-size"),
        search,
    )
    top = [control.bounding_box() for control in controls]
    assert all(box and box["height"] >= 44 for box in top)
    actual = [box for box in top if box is not None]
    assert all(a["x"] + a["width"] <= b["x"] for a, b in zip(actual, actual[1:], strict=False))
    assert max(box["y"] for box in actual) < min(box["y"] + box["height"] for box in actual)

    environment.select_option("sandbox")
    keyword.fill(query)
    with page.expect_response("**/api/catalog-page?*") as response:
        keyword.press("Enter")
    assert response.value.ok
    expect(page.get_by_role("button", name="条件をクリア", exact=True)).to_be_visible()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(table.get_by_role("link")).to_have_count(12)
    expect(keyword).to_have_value(query)
    for key, value in (("q", query), ("environment", "sandbox")):
        assert parse_qs(urlsplit(page.url).fragment.partition("?")[2])[key] == [value]
    expect(environment).to_have_value("sandbox")
    assert label.evaluate("el => el.offsetHeight <= parseFloat(getComputedStyle(el).lineHeight) + 1")
    for control, before in zip(controls, top, strict=True):
        after = control.bounding_box()
        assert before and after and before["y"] == after["y"] and after["height"] >= 44
    assert visible_table_ratio(table) >= 0.70
    capture(page, "inventory-short-desktop", "高さが限られるウィンドウで提供一覧と検索を表示")
