"""検索ボタンを押した直後に商品を選んでも、一覧条件を詳細へ引き継がない。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


def test_queued_search_does_not_retarget_detail(
    portal_session: PortalSession, request: pytest.FixtureRequest
) -> None:
    """検索と行選択が重なっても、詳細から元の一覧へ戻れる。"""
    api, page, _ = portal_session
    title = "倉庫在庫 照会"
    _, asset = publish(api, headers(api, "provider"), {**FORM, "name": title})
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    page.get_by_label("キーワードで検索").fill("倉庫在庫")
    row = page.get_by_role("table", name="API一覧").get_by_role("link", name=title, exact=True)
    expect(row).to_be_visible()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    requested: list[str] = []
    page.on("request", lambda req: requested.append(req.url))
    row.evaluate("""link => {
        document.querySelector("form.catalog-search").requestSubmit();
        link.click();
    }""")
    base = str(api.base_url).rstrip("/")
    expect(
        page.get_by_role("heading", level=1, name=title, exact=True),
        "[catalog-search-stays-on-list] 選んだ商品の詳細へ進む",
    ).to_be_visible()
    assert [url for url in requested if urlsplit(url).path.startswith("/api/apis/")] == [
        f"{base}/api/apis/{asset['id']}"
    ], "[catalog-search-stays-on-list] 検索条件を商品IDの一部として送らない"
    assert not any(
        parts.path == "/api/catalog-page" and parse_qs(parts.query).get("q") == ["倉庫在庫"]
        for parts in map(urlsplit, requested)
    ), "[catalog-search-stays-on-list] 詳細へ進んだ後は以前の検索を実行しない"
    capture_image(
        request.node, "catalog-search-navigation", page, "catalog-search-race-detail", "選んだ商品の詳細"
    )
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    expect(back).to_have_attribute("href", "#/catalog")
    back.press("Enter")
    expect(page).to_have_url(base + "/#/catalog")
    expect(row).to_be_focused()
