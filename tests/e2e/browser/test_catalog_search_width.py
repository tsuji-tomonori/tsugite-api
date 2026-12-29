"""狭い画面の一覧で、フィルター適用後も入力と操作を同時に確認する。"""

import os
import re

import httpx
import pytest
from playwright.sync_api import Page, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.e2e.browser.test_layout import assert_action_spacing, assert_header_row
from tests.e2e.browser.test_portal import demo_url
from tests.support.catalog_journey import navigate
from tests.support.list_layout import visible_table_ratio
from tests.support.screenshots import capture_image

__all__ = ["demo_url"]


def check_controls(page: Page, width: int, route: str) -> str:
    """狭幅で検索語を読み直せ、表の表示領域を押し下げないことを確認する。"""
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth && scrollX === 0")
    query = page.get_by_label("キーワードで検索")
    search = page.get_by_role("button", name="検索", exact=True)
    field, submit = query.bounding_box(), search.bounding_box()
    assert field is not None and submit is not None
    assert field["width"] >= width / 2, f"[catalog-keyword-width] {route} {width}px"
    assert field["height"] >= 44 and submit["height"] >= 44
    assert abs(submit["y"] - field["y"]) <= 1
    assert field["x"] + field["width"] + 4 <= submit["x"]
    last = field["x"] - 4
    for label in ("提供環境", "タグ", "表示件数"):
        control = page.get_by_label(label, exact=True)
        expect(control, "[catalog-conditions-visible]").to_be_visible()
        box = control.bounding_box()
        assert box and box["height"] >= 44 and box["y"] >= field["y"] + field["height"] + 4
        assert last + 4 <= box["x"] and box["x"] + box["width"] <= width
        last = box["x"] + box["width"]
    table = page.get_by_role("table", name="API一覧")
    expect(table.locator("tbody tr")).to_have_count(12)
    assert table.evaluate("""el => {
        const viewport = el.closest('.result-table').getBoundingClientRect()
        const [name, tag] = el.tHead.rows[0].cells
        return name.getBoundingClientRect().left >= viewport.left &&
            Math.abs(tag.getBoundingClientRect().right - viewport.right) <= 2
    }"""), f"[catalog-whole-columns] {route} {width}px"
    ratio = visible_table_ratio(table)
    minimum = 0.55 if width == 320 else 0.62
    assert ratio >= minimum, f"[catalog-compact-results] {route} {width}px: {ratio:.3f}"
    if route == "inventory":
        heading = page.get_by_role("heading", name="提供するAPI", exact=True)
        count = page.locator(".list-count h2")
        register = page.get_by_role("button", name="APIを登録", exact=True)
        title, total, start = (item.bounding_box() for item in (heading, count, register))
        assert title and total and start and start["height"] >= 44
        assert title["x"] + title["width"] <= total["x"] < total["x"] + total["width"], (
            "[inventory-title-controls] 見出しと件数が重ならない"
        )
        if width == 320:
            bar = page.locator(".console-tools").bounding_box()
            assert page.get_by_role("button", name="APIを登録", exact=True).count() == 1
            assert bar and abs(bar["y"] - start["y"]) <= 2, (
                "[inventory-short-phone-register] 現在地と同じ行に登録ボタンを配置する"
            )
            assert_action_spacing(page)
            assert_header_row(page)
            assert page.locator(".crumb strong").evaluate("el => el.scrollWidth <= el.clientWidth")
        else:
            assert total["x"] + total["width"] <= start["x"], (
                "[inventory-title-controls] 見出し、件数と登録を重ねず左から表示する"
            )
            assert max(box["y"] for box in (title, total, start)) < min(
                box["y"] + box["height"] for box in (title, total, start)
            ), "[inventory-title-controls] 見出し、件数と登録を重ねず同じ行に表示する"
    return f"{route} {width}px: 検索欄 {field['width']:.1f}px、結果表の表示高さ {ratio:.2%}"


def test_catalog_search_width_after_filter(demo_url: str, request: pytest.FixtureRequest) -> None:
    """公開カタログで検索語・環境・タグ・件数と結果表を最初から一緒に確認できる。"""
    verify_search_width(demo_url, request, "利用チーム", "APIカタログ", "catalog")


def test_inventory_search_width_after_filter(demo_url: str, request: pytest.FixtureRequest) -> None:
    """提供一覧の検索・登録と結果表を狭幅でも操作でき、中間幅で見出しが欠けない。"""
    verify_search_width(demo_url, request, "提供チーム", "提供するAPI", "inventory")


def verify_search_width(
    demo_url: str, request: pytest.FixtureRequest, role: str, screen: str, route: str
) -> None:
    """キーワードと環境の組み合わせ・環境だけの検索で、一覧と案内文が収まることを測る。"""
    with httpx.Client(base_url=demo_url + "/api/", trust_env=False) as api:
        seed(api, 1)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.goto(demo_url)
        page.get_by_role("button", name=role, exact=True).click(timeout=30000)
        for width, height, theme in ((320, 640, "dark"), (390, 844, "light")):
            page.set_viewport_size({"width": width, "height": height})
            page.get_by_role("combobox", name="表示モード").select_option(theme)
            navigate(page, screen)
            expect(page.get_by_role("heading", name="API一覧（24件）")).to_be_visible()
            request.node.user_properties.append(("finding", check_controls(page, width, route)))
            query = page.get_by_label("キーワードで検索")
            query.fill("札幌")
            panel = page.locator(".catalog-facets")
            expect(panel).to_be_visible()
            bounds = panel.bounding_box()
            assert bounds is not None and bounds["width"] >= width - 36
            if route == "inventory" and width == 320:
                assert_action_spacing(page)
            page.get_by_label("提供環境").select_option("sandbox")
            query.press("Enter")
            expect(page).to_have_url(re.compile(r"environment=sandbox"))
            expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
            expect(page.get_by_role("button", name="条件をクリア", exact=True)).to_be_visible()
            expect(page.get_by_label("提供環境")).to_have_value("sandbox")
            expect(query).to_have_value("札幌")
            request.node.user_properties.append(("finding", check_controls(page, width, route)))
            capture_image(
                request.node,
                "catalog-search-width",
                page,
                f"{route}-search-width-{width}",
                f"{width}pxの{screen}で入力済み検索語と条件、一覧の表示領域を確認",
            )
            page.goto(f"{demo_url.rstrip('/')}/#/{route}")
        table = page.get_by_role("table", name="API一覧")
        expect(table.locator("tbody tr")).to_have_count(12)
        for width in (481, 768, 790, 940, 1024):
            page.set_viewport_size({"width": width, "height": 844})
            expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
                "aria-expanded", "true" if width > 780 else "false"
            )
            assert table.evaluate("""el => {
                const area = el.closest('.result-table').getBoundingClientRect()
                const headers = [...el.tHead.rows[0].cells].filter(cell => {
                    const box = cell.getBoundingClientRect()
                    return box.width && box.left < area.right - 2
                })
                return headers.length >= 4 && headers.every(cell =>
                    cell.getBoundingClientRect().right <= area.right + 1 &&
                    cell.scrollWidth <= cell.clientWidth + 1
                ) && document.documentElement.scrollWidth <= innerWidth
            }"""), f"[catalog-tablet-columns] {route} {width}px"
        # 環境だけで絞り込むと、検索の案内文と「条件をクリア」が同時に表示される。
        query = page.get_by_label("キーワードで検索")
        page.get_by_label("提供環境").select_option("sandbox")
        query.press("Enter")
        expect(page.get_by_role("button", name="条件をクリア", exact=True)).to_be_visible()
        expect(query).to_have_value("")
        for width, height in (
            (320, 640),
            (1011, 844),
            (1097, 844),
            (1120, 844),
            (1161, 844),
            (1250, 572),
        ):
            page.set_viewport_size({"width": width, "height": height})
            expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
                "aria-expanded", "true" if width > 780 else "false"
            )
            assert query.evaluate("""el => {
                const style = getComputedStyle(el)
                const hint = getComputedStyle(el, '::placeholder')
                const context = document.createElement('canvas').getContext('2d')
                context.font = [hint.fontStyle, hint.fontWeight, hint.fontSize, hint.fontFamily].join(' ')
                const space = el.getBoundingClientRect().width
                    - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)
                    - parseFloat(style.borderLeftWidth) - parseFloat(style.borderRightWidth)
                return el.placeholder && context.measureText(el.placeholder).width <= space
            }"""), f"[catalog-search-hint] {route} {width}px"
            if width == 1097:
                capture_image(
                    request.node,
                    "catalog-search-width",
                    page.locator(".list-tools"),
                    f"{route}-environment-only",
                    f"環境だけで絞り込んだ{screen}で検索の案内文を最後まで表示",
                )
        browser.close()
