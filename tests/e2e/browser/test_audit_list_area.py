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
    """二つの監査一覧で検索欄と表を同時に表示し、照合とキーボードでの横移動を保つ。"""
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
        minimum = 0.52 if width == 320 else 0.62 if width == 390 else 0.65 if height == 572 else 0.70
        assert ratio >= minimum, f"[audit-list-area] {route} {width}×{height}: {ratio:.6f} < {minimum}"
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
        search = page.locator("#access-id" if route == "監査履歴" else "#audit-id")
        choice = page.locator("#f-hours" if route == "監査履歴" else "#audit-action")
        download = page.get_by_role("button", name="ダウンロードして保存", exact=False)
        for control in (search, choice, download):
            expect(control).to_be_in_viewport()
            assert (box := control.bounding_box()) and box["height"] >= 44
        if route == "監査履歴":
            more = page.get_by_role("button", name="詳細条件", exact=True)
            more.press("Enter")
            dialog = page.get_by_role("dialog", name="詳細条件")
            expect(dialog).to_be_visible()
            dialog.get_by_role("button", name="キャンセル").press("Enter")
            expect(dialog).to_be_hidden()
            expect(more).to_be_focused()
        else:
            expect(page.get_by_role("button", name="詳細条件")).to_have_count(0)
        use_width(page, width, height)
        capture(page, f"audit-list-{image}", f"{route}の検索条件と結果表（{width}×{height}）")
        if width < 781:
            assert table.evaluate("""el => {
                const right = el.closest('.result-table').getBoundingClientRect().right
                return Math.abs(el.tHead.rows[0].cells[1].getBoundingClientRect().right - right) <= 2
            }"""), f"[audit-whole-columns] {route} {width}px"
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
