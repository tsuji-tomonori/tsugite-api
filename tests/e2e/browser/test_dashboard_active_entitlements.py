"""選んだ所属の利用権と承認済み申請を実ブラウザーで区別する。"""

import re
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_dashboard_project_scope import count_card, prepare_projects
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.e2e.browser.test_version_migration import VIEWS
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で有効な利用権と承認を区別する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で有効な利用権と承認を区別する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色で有効な利用権と承認を区別する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅・暗色で有効な利用権と承認を区別する。"),
        ),
    ),
)
def test_dashboard_active_entitlements(
    portal_session: PortalSession, tmp_path: Path, width: int, mode: str
) -> None:
    """現在有効な環境数を申請と区別し、所属切り替えと一時失敗後も本人の情報だけを表示する。"""
    api, page, capture = portal_session
    prepare_projects(api, tmp_path / "portal.db")
    admin, reader = (headers(api, role) for role in ("admin", "consumer"))
    requests = api.get("/api/requests", headers=reader).raise_for_status().json()
    stopped_asset = next(
        item["asset_id"]
        for item in requests
        if item["project"] == "finance" and item["status"] == "approved"
    )
    api.put(
        f"/api/apis/{stopped_asset}/suspension", headers=admin, params={"suspended": True}
    ).raise_for_status()

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "利用状況")
    endpoint = "/api/dashboard/active-entitlements"
    with page.expect_response(lambda item: urlsplit(item.url).path == endpoint) as loaded:
        page.get_by_role("button", name="所属プロジェクトで絞る", exact=True).press("Enter")
    assert parse_qs(urlsplit(loaded.value.url).query) == {"project": ["finance"]}
    assert loaded.value.ok and set(loaded.value.json()) == {
        "active_count",
        "active_product_count",
        "as_of",
    }
    selector = page.get_by_label("利用プロジェクト", exact=True)
    expect(selector).to_have_value("finance")
    entitlement = count_card(page, "有効なAPI・環境")
    products = count_card(page, "利用できるAPI商品数（版・環境の重複を除く）")
    expect(products).to_have_text("0")
    approval = count_card(page, "承認済みの利用申請")
    expect(entitlement, "[dashboard-entitlement-not-approval]").to_have_text("0")
    expect(approval).to_have_text("1")
    expect(
        page.get_by_text(re.compile(r"^確認時刻：\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC$"))
    ).to_be_visible()
    capture(page, "dashboard-effective-zero", "一時停止した商品は承認済みでも有効な利用権0件")

    page.route(
        "**/api/metrics?**",
        lambda route: route.fulfill(status=503, json={"detail": "合成の集計失敗"}),
        times=1,
    )
    dispatch_calls: list[tuple[str, bool]] = []
    selected_project_submitted = False

    def observe_dispatch(route: Route) -> None:
        query = parse_qs(urlsplit(route.request.url).query)
        if query == {"project": ["dispatch"]}:
            dispatch_calls.append((route.request.method, selected_project_submitted))
        route.continue_()

    page.route("**/api/dashboard/active-entitlements?**", observe_dispatch)
    selector.select_option("dispatch")
    expect(selector).to_have_value("dispatch")
    expect(page.get_by_text("現在の絞り込み：A 会計", exact=True)).to_be_visible()
    assert not dispatch_calls
    choose = page.get_by_role("button", name="選んだプロジェクトを表示", exact=True)
    selected_project_submitted = True
    choose.press("Enter")
    expect(page.get_by_text("メトリクスを取得できませんでした。", exact=True)).to_be_visible()
    expect(approval).to_have_text("2")
    expect(entitlement, "[dashboard-entitlement-scoped-value]").to_have_text("1")
    expect(products).to_have_text("1")
    expect(page.locator(".recent-call")).to_have_count(2)
    assert dispatch_calls == [("GET", True)]
    capture(
        page, "dashboard-effective-independent", "UTC利用統計が失敗しても同じ所属の承認と有効件数を保持"
    )

    page.route(
        "**/api/dashboard/active-entitlements?**",
        lambda route: route.fulfill(status=503, json={"detail": "合成の利用権取得失敗"}),
        times=1,
    )
    with page.expect_response(lambda response: urlsplit(response.url).path == endpoint) as failed:
        choose.press("Enter")
    assert failed.value.status == 503
    assert parse_qs(urlsplit(failed.value.url).query) == {"project": ["dispatch"]}
    unavailable = page.get_by_text("有効な利用権を取得できませんでした。", exact=True)
    checked = page.get_by_text(re.compile(r"^確認時刻：\d{4}-\d\d-\d\d \d\d:\d\d:\d\d UTC$"))
    expect(unavailable).to_be_visible()
    expect(entitlement).to_have_count(0)
    expect(products).to_have_count(0)
    expect(checked).to_have_count(0)
    expect(approval).to_have_text("2")
    expect(count_card(page, "直近24時間の呼び出し")).to_have_text("3")
    expect(page.locator(".recent-call")).to_have_count(2)
    capture(page, "dashboard-effective-unavailable", "有効件数の取得失敗を0とは表示せず、他の情報は残す")

    with page.expect_response(lambda response: urlsplit(response.url).path == endpoint) as recovered:
        page.get_by_role("button", name="利用状況を再読み込み", exact=True).press("Enter")
    assert recovered.value.ok
    assert parse_qs(urlsplit(recovered.value.url).query) == {"project": ["dispatch"]}
    projection = recovered.value.json()
    assert projection["active_count"] == projection["active_product_count"] == 1
    expect(entitlement).to_have_text("1")
    expect(products).to_have_text("1")
    expect(checked).to_be_visible()
    expect(approval).to_have_text("2")
    expect(selector).to_have_value("dispatch")
    expect(unavailable).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


@pytest.mark.parametrize(("width", "mode"), VIEWS)
def test_chapter08_my_projects_and_product_totals(
    portal_session: PortalSession, tmp_path: Path, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """現在の本人所属2件で、別のAPI商品合計と同じ所属への導線を照合する。"""
    api, page, capture = portal_session
    prepare_projects(api, tmp_path / "portal.db")
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "プロジェクト")
    table = page.get_by_role("table", name="プロジェクト一覧")
    expect(table.locator("tbody tr")).to_have_count(2)
    expect(table.get_by_role("row").filter(has_text="C 兼務先ではない")).to_have_count(0)
    for name, total in (("A 会計", "1"), ("B 出荷", "2")):
        row = table.get_by_role("row").filter(has_text=name)
        expect(row.get_by_role("cell", name=total, exact=True)).to_be_visible()
        expect(row.get_by_role("cell", name="所属", exact=True)).to_be_visible()
        expect(row.get_by_role("button", name=name + "の利用状況", exact=True)).to_be_visible()
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    shipping = table.get_by_role("row").filter(has_text="B 出荷")
    product_count = shipping.get_by_role("cell", name="2", exact=True)
    # 表全体の外枠はスクロール領域に隠れる。確認した件数を表示して赤枠で示す。
    product_count.scroll_into_view_if_needed()
    if width == 390:
        product_count.evaluate(
            """(cell) => {
                const tableWindow = cell.closest('.result-table');
                const heading = cell.parentElement.querySelector('th[scope="row"]');
                tableWindow.scrollBy({
                    left: cell.getBoundingClientRect().left - heading.getBoundingClientRect().right - 6,
                    behavior: 'instant',
                });
            }"""
        )
    assert product_count.evaluate(
        """(cell) => {
            const text = document.createRange();
            text.selectNodeContents(cell);
            const {x, y, width, height} = text.getBoundingClientRect();
            return width > 0 && height > 0
                && cell.contains(document.elementFromPoint(x + width / 2, y + height / 2));
        }"""
    ), "API商品数の実値が固定列や画面外に隠れています"
    capture_scene(request.node, page, 442, 0, "consumer", product_count)
    capture(page, "chapter08-project-product-counts", "本人所属ごとのAPI商品数")
    shipping.get_by_role("button", name="B 出荷の利用状況", exact=True).press("Enter")
    expect(page.get_by_text("現在の絞り込み：B 出荷", exact=True)).to_be_visible()
    expect(count_card(page, "利用できるAPI商品数（版・環境の重複を除く）")).to_have_text("2")
