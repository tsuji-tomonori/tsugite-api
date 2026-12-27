"""記録が多い場合の監査一覧の表示領域を検証する。"""

from __future__ import annotations

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.e2e.browser.test_layout import assert_action_spacing
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.e2e.browser.test_section_navigation import follow_tabs
from tests.support.catalog import approved, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.list_layout import visible_table_ratio

__all__ = ["portal_session"]


def use_width(page: Page, width: int, height: int) -> None:
    """幅に対応するナビに切り替わり、表の最初から読める位置に戻す。"""
    page.set_viewport_size({"width": width, "height": height})
    expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
        "aria-expanded", "false" if width <= 780 else "true"
    )
    page.evaluate("scrollTo(0, 0)")


def assert_keyboard_scroll(page: Page, table: Locator, name: str) -> None:
    """見出しとデータが一緒に移動し、画面全体は横に動かない。"""
    region = page.get_by_role("region", name=name, exact=True)
    header = table.get_by_role("columnheader").last
    cell = table.locator("tbody tr").first.get_by_role("cell").last
    before = (
        header.evaluate("e => e.getBoundingClientRect().x"),
        cell.evaluate("e => e.getBoundingClientRect().x"),
    )
    region.focus()
    region.press("ArrowRight")
    page.wait_for_function(
        "label => document.querySelector(`[role=region][aria-label=${JSON.stringify(label)}]`).scrollLeft > 0",
        arg=name,
    )
    moved = region.evaluate("e => e.scrollLeft")
    assert moved > 0 and page.evaluate("scrollX") == 0
    assert header.evaluate("e => e.offsetLeft") == cell.evaluate("e => e.offsetLeft")
    assert abs(before[0] - before[1]) <= 1


@pytest.mark.parametrize(
    ("theme", "width", "height"),
    [
        pytest.param(
            "ダーク",
            320,
            640,
            id="small-dark",
            marks=pytest.mark.case_detail("小さく低い画面のダーク表示"),
        ),
        pytest.param(
            "ライト",
            390,
            844,
            id="mobile-light",
            marks=pytest.mark.case_detail("スマートフォン幅のライト表示"),
        ),
        pytest.param(
            "ライト",
            1366,
            572,
            id="short-desktop",
            marks=pytest.mark.case_detail("高さが限られるPCのライト表示"),
        ),
        pytest.param(
            "ダーク", 1366, 900, id="desktop-dark", marks=pytest.mark.case_detail("PC幅のダーク表示")
        ),
    ],
)
def test_audit_list_area(
    portal_session: PortalSession, theme: str, width: int, height: int, request: pytest.FixtureRequest
) -> None:
    """条件を閉じた二つの監査一覧に画面高の70%を使い、検索・照合・横移動を保つ。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    _, _, path = approved(api, owner, user)
    credentials = invocation_headers(api, user)
    requests = [
        api.get(path, headers=credentials).raise_for_status().headers["x-request-id"] for _ in range(22)
    ]
    page.set_viewport_size({"width": width, "height": height})
    open_portal(api, page, "監査担当")
    page.get_by_label("表示モード", exact=True).select_option(label=theme)
    for route, name, count, image in (
        ("監査履歴", "監査履歴一覧", 20, "history"),
        ("業務操作履歴", "業務操作履歴一覧", 30, "operations"),
    ):
        navigate(page, route)
        table = page.get_by_role("table", name=name)
        expect(table.locator("tbody tr")).to_have_count(count)
        use_width(page, width, height)
        ratio = visible_table_ratio(table)
        assert ratio >= 0.70, f"[audit-list-area] {route} {width}×{height}: {ratio:.6f} < 0.70"
        assert_action_spacing(page)
        request.node.user_properties.append(
            ("finding", f"実測値：{route} {width}×{height}の結果表は画面高の{ratio:.2%}。")
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if height >= 900:
            heading_top = page.locator(".content > .page-heading").evaluate(
                """heading => heading.getBoundingClientRect().top
                    - heading.parentElement.getBoundingClientRect().top"""
            )
            assert heading_top == 24, (
                f"[audit-list-roomy-heading-inset] {route} {width}×{height}: {heading_top}px"
            )
        toggle = page.locator("summary").filter(has_text="検索条件")
        download = page.get_by_role("button", name="ダウンロードして保存", exact=False)
        expect(download).to_be_visible()
        assert all((box := el.bounding_box()) and box["height"] >= 44 for el in (toggle, download))
        assert (message := toggle.bounding_box()) and message["y"] < height
        panel = toggle.locator("..").locator(".disclosure-body")
        expect(panel).to_be_hidden()
        toggle.press("Enter")
        expect(panel).to_be_visible()
        toggle.press("Space")
        expect(panel).to_be_hidden()
        use_width(page, width, height)
        capture(page, f"audit-list-{image}", f"{route}の検索条件と結果表（{width}×{height}）")
        if width < 781:
            assert_keyboard_scroll(page, table, name)
            if route == "監査履歴" and width <= 360:
                region = page.get_by_role("region", name=name, exact=True)
                expect(region).to_be_focused()
                expect(region, "[audit-list-focus-clearance]").to_have_css("outline-offset", "-3px")

    use_width(page, width, height)
    follow_tabs(page, "監査履歴の表示", ["アクセスログ", "業務操作履歴"], ["アクセスログ"])
    key = page.get_by_label("照合するリクエストID", exact=True)
    label = page.locator("#access-id-label")
    expect(label).to_be_visible()
    assert label.evaluate("e => e.scrollWidth <= e.clientWidth + 1")
    key.fill(requests[0])
    key.press("Enter")
    listing = page.get_by_role("table", name="監査履歴一覧")
    expect(listing.locator("tbody tr")).to_have_count(1)
    expect(listing.get_by_role("link", name=requests[0], exact=True)).to_be_visible()
    listing.get_by_role("button", name="業務操作履歴で照合").press("Enter")
    history = page.get_by_role("table", name="業務操作履歴一覧")
    expect(history.locator("tbody tr")).to_have_count(2)
    expect(history.get_by_text(requests[0], exact=True)).to_have_count(2)
