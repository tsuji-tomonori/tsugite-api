"""公開カタログの一時障害と、検索に該当しない場合を区別する。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            1440,
            "light",
            id="desktop-light",
            marks=pytest.mark.case_detail("通常幅の明色表示"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("スマートフォン幅のダーク表示"),
        ),
    ],
)
def test_catalog_retries_read_with_the_same_filters(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """一時障害では古い商品・件数を隠し、条件を保って再取得する。"""
    api, page, capture = portal_session
    title = "再取得試験専用の在庫台帳"
    publish(api, headers(api, "provider"), {**FORM, "name": title, "slug": "retry-catalog-fixture"})
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "APIカタログ")
    hit = page.get_by_role("link", name=title, exact=True)
    expect(hit).to_be_visible()

    filters = page.locator(".catalog-search [data-list-filters]")
    filters.locator("summary").press("Enter")
    environment = page.get_by_label("提供環境", exact=True)
    keyword = page.get_by_role("textbox", name="キーワードで検索")
    environment.select_option("sandbox")
    attempts: list[dict[str, list[str]]] = []

    def read(route: Route) -> None:
        """合成ブラウザーの一致した読み取りだけ、一時障害にする。"""
        params = parse_qs(urlsplit(route.request.url).query)
        if params.get("inventory") != ["false"] or params.get("q") != [title]:
            route.continue_()
            return
        assert route.request.method == "GET"
        attempts.append(params)
        if len(attempts) <= 2:
            route.fulfill(status=503, json={"detail": "合成テストの一時障害"})
        else:
            route.continue_()

    page.route("**/api/catalog-page?*", read)
    keyword.fill(title)
    keyword.press("Enter")
    warning = page.get_by_role("heading", name="APIカタログを読み込めませんでした", exact=True)
    expect(warning, "[catalog-read-failure-not-absence]").to_be_visible()
    expect(hit).to_have_count(0)
    expect(page.get_by_role("heading", name="API一覧", exact=True)).to_be_visible()
    nothing = page.get_by_role("heading", name="該当するAPIはありません。", exact=True)
    expect(nothing).to_have_count(0)
    expect(page.get_by_text("合成テストの一時障害", exact=True)).to_have_count(0)
    expect(keyword).to_have_value(title)
    expect(environment).to_have_value("sandbox")
    if not filters.evaluate("element => element.open"):
        filters.locator("summary").press("Enter")
    if width == 390:
        bounds = keyword.bounding_box()
        assert bounds and bounds["width"] >= width / 2, "[catalog-retry-readable-keyword]"
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    applied = page.url
    capture(page, "catalog-read-failed", "一時障害では以前の行や件数を出さず、再取得を案内する")

    retry = page.get_by_role("button", name="一覧を再試行", exact=True)
    with page.expect_response("**/api/catalog-page?*") as failed_again:
        retry.press("Enter")
    assert failed_again.value.status == 503
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(retry).to_be_focused()
    expect(filters, "[catalog-retry-filters]").to_have_js_property("open", True)
    expect(page).to_have_url(applied)
    with page.expect_response("**/api/catalog-page?*") as recovered:
        retry.press("Enter")
    assert recovered.value.ok
    expect(hit).to_be_visible()
    expect(warning).to_have_count(0)
    expect(filters).to_have_js_property("open", True)
    expect(keyword).to_have_value(title)
    expect(environment).to_have_value("sandbox")
    expect(page.get_by_role("heading", name="APIカタログ", exact=True)).to_be_focused()
    assert (
        attempts
        == [{"inventory": ["false"], "q": [title], "environment": ["sandbox"], "page": ["1"]}] * 3
    )
    expect(page).to_have_url(applied)
    capture(page, "catalog-read-recovered", "同じ条件で再取得した商品だけを表示する")

    keyword.fill("qazxswedcvfrt190283")
    keyword.press("Enter")
    expect(nothing).to_be_visible()
    expect(warning).to_have_count(0)
    expect(page.get_by_role("heading", name="API一覧（0件）", exact=True)).to_be_visible()
