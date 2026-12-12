"""提供一覧で初回・該当なし・読込失敗を見分け、同じ条件で再試行する。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅の明色表示")
        ),
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("スマートフォン幅のライト表示"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("スマートフォン幅のダーク表示")
        ),
    ],
)
def test_provider_inventory_states(portal_session: PortalSession, width: int, mode: str) -> None:
    """絞り込んだ一覧の一時障害で件数を出さず、再試行後も条件を失わない。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "提供するAPI")
    terms = page.get_by_role("textbox", name="キーワードで検索")
    first_registration = page.get_by_role("link", name="APIを登録する", exact=True)
    query_advice = page.get_by_text("キーワード・提供環境・タグを変更して検索してください。")
    expect(first_registration).to_have_attribute("href", "#/register")
    expect(query_advice).to_have_count(0)

    filters = page.locator(".catalog-search details")
    filters.locator("summary").press("Enter")
    page.get_by_label("提供環境", exact=True).select_option("sandbox")
    terms.fill("異なる条件")
    terms.press("Enter")
    expect(query_advice).to_be_visible()
    expect(first_registration).to_have_count(0)
    expect(page.get_by_role("heading", name="API一覧（0件）", exact=True)).to_be_visible()

    calls: list[dict[str, list[str]]] = []

    def temporarily_unavailable(route: Route) -> None:
        """合成ブラウザー内で該当する読み取りだけを二度失敗させる。"""
        params = parse_qs(urlsplit(route.request.url).query)
        if params.get("inventory") != ["true"] or params.get("q") != ["同じ条件"]:
            route.continue_()
            return
        assert route.request.method == "GET"
        calls.append(params)
        if len(calls) <= 2:
            route.fulfill(status=503, json={"detail": "合成テストの一時障害"})
        else:
            route.continue_()

    page.route("**/api/catalog-page?*", temporarily_unavailable)
    terms.fill("同じ条件")
    terms.press("Enter")
    error_title = page.get_by_role("heading", name="提供するAPIを読み込めませんでした", exact=True)
    expect(error_title, "[inventory-load-error]").to_be_visible()
    expect(page.get_by_role("alert")).to_contain_text("同じ条件で再試行できます。")
    expect(page.get_by_text("合成テストの一時障害", exact=True)).to_have_count(0)
    expect(page.get_by_role("heading", name="API一覧（0件）", exact=True)).to_have_count(0)
    expect(query_advice).to_have_count(0)
    expect(first_registration).to_have_count(0)
    expect(terms).to_have_value("同じ条件")
    expect(page.get_by_label("提供環境", exact=True)).to_have_value("sandbox")
    applied = page.url
    capture(page, "inventory-read-failed", "取得に失敗したため、件数と該当なしを表示しない")

    retry = page.get_by_role("button", name="一覧を再試行", exact=True)
    if not filters.evaluate("details => details.open"):
        filters.locator("summary").press("Enter")
    with page.expect_response("**/api/catalog-page?*") as second:
        retry.press("Enter")
    assert second.value.status == 503
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(retry, "[inventory-retry-focus]").to_be_focused()
    expect(filters, "[inventory-retry-filters]").to_have_js_property("open", True)
    expect(page).to_have_url(applied)

    with page.expect_response("**/api/catalog-page?*") as third:
        retry.press("Enter")
    assert third.value.ok
    expect(retry).to_have_count(0)
    expect(error_title).to_have_count(0)
    expect(query_advice).to_be_visible()
    expect(
        page.get_by_role("heading", name="提供するAPI", exact=True), "[inventory-retry-completion-focus]"
    ).to_be_focused()
    expect(terms).to_have_value("同じ条件")
    assert filters.evaluate("details => details.open")
    expect(page.get_by_label("提供環境", exact=True)).to_have_value("sandbox")
    assert page.url == applied and len(calls) == 3 and all(params == calls[0] for params in calls)
    assert calls[0] == {
        "inventory": ["true"],
        "q": ["同じ条件"],
        "environment": ["sandbox"],
        "page": ["1"],
    }
    capture(
        page, "inventory-retry-matched-none", "同じ条件で再試行でき、取得成功後にだけ該当なしと表示する"
    )

    page.get_by_role("button", name="条件をクリア").press("Enter")
    expect(first_registration).to_be_visible()
    expect(query_advice).to_have_count(0)
    expect(page.get_by_role("heading", name="まだAPIを登録していません。", exact=True)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(
        page, "inventory-first-registration", "未登録の一覧は絞り込み条件の変更ではなく初回登録を案内"
    )
