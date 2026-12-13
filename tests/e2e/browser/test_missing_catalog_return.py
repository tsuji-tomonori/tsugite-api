"""詳細を開いた商品が一覧からなくなった場合の復帰を検証する。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    "method",
    [
        pytest.param("link", id="back-link", marks=pytest.mark.case_detail("戻りリンクをEnterで開く")),
        pytest.param(
            "history", id="browser-back", marks=pytest.mark.case_detail("ブラウザーの履歴で戻る")
        ),
    ],
)
def test_missing_catalog_row_returns_to_heading(portal_session: PortalSession, method: str) -> None:
    """元の行を取得できないときは、条件を保持し、別の行を選ばず一覧の見出しに戻る。"""
    api, page, capture = portal_session
    query = "再取得用の配送台帳"
    title, other = query + "A", query + "B"
    provider = headers(api, "provider")
    _, removed = publish(api, provider, {**FORM, "name": title, "slug": "catalog-return-absent"})
    publish(api, provider, {**FORM, "name": other, "slug": "catalog-return-neighbor"})
    page.set_viewport_size({"width": 390, "height": 844})
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    filters = page.locator(".catalog-search details[data-list-filters]")
    filters.locator("summary").press("Enter")
    env = page.get_by_label("提供環境", exact=True)
    env.select_option("sandbox")
    keyword = page.get_by_label("キーワードで検索")
    keyword.fill(query)
    with page.expect_response("**/api/catalog-page?*") as result:
        keyword.press("Enter")
    assert result.value.ok
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(page.get_by_role("link", name=title, exact=True)).to_be_visible()
    if not filters.evaluate("el => el.open"):
        filters.locator("summary").press("Enter")
    expect(env).to_be_visible()
    origin = page.url
    page.get_by_role("link", name=title, exact=True).press("Enter")
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    expect(back).to_have_attribute("href", "#" + origin.partition("#")[2])

    def without_row(route: Route) -> None:
        params = parse_qs(urlsplit(route.request.url).query)
        if params.get("q") != [query] or params.get("environment") != ["sandbox"]:
            route.continue_()
            return
        assert route.request.method == "GET" and params["inventory"] == ["false"]
        response = route.fetch()
        assert response.ok
        catalog = response.json()
        items = [item for item in catalog["items"] if item["id"] != removed["id"]]
        assert catalog["total"] == 2 and len(items) == 1
        catalog.update(items=items, total=1)
        catalog.get("statuses", {}).pop(removed["id"], None)
        route.fulfill(response=response, json=catalog)

    page.route("**/api/catalog-page?*", without_row)
    if method == "link":
        back.press("Enter")
    else:
        page.go_back()
    expect(page).to_have_url(origin)
    expect(page.get_by_role("heading", name="API一覧（1件）", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name=title, exact=True)).to_have_count(0)
    remaining = page.get_by_role("link", name=other, exact=True)
    expect(remaining).to_be_visible()
    heading = page.get_by_role("heading", name="APIカタログ", level=1, exact=True)
    expect(heading, "[list-return-missing-row] 一覧見出しに戻る").to_be_focused(timeout=3000)
    expect(filters).to_have_js_property("open", True)
    expect(env).to_have_value("sandbox")
    expect(keyword).to_have_value(query)
    expect(remaining).not_to_be_focused()
    return_path = "戻りリンク" if method == "link" else "ブラウザーの履歴"
    capture(page, "catalog-return-missing", f"{return_path}：対象が一覧から外れても同じ条件で一覧に戻る")
