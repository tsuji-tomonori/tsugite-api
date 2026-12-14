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
    filters = page.locator(".catalog-search summary")
    search = page.get_by_role("button", name="検索", exact=True)
    field, submit, disclosure = query.bounding_box(), search.bounding_box(), filters.bounding_box()
    assert field is not None and submit is not None and disclosure is not None
    assert field["width"] >= 120 + (width - 320) * 0.5, f"[catalog-keyword-width] {route} {width}px"
    assert all(abs(box["y"] - field["y"]) <= 8 for box in (submit, disclosure))
    assert all(box["height"] >= 44 for box in (field, submit, disclosure))
    assert (
        field["x"] + field["width"] <= submit["x"] and submit["x"] + submit["width"] <= disclosure["x"]
    )
    table = page.get_by_role("table", name="API一覧")
    expect(table.locator("tbody tr")).to_have_count(12)
    expect(page.get_by_label("提供環境")).to_be_hidden()
    ratio = visible_table_ratio(table)
    assert ratio >= 0.70, f"[catalog-compact-results] {route} {width}px: {ratio:.3f}"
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
        else:
            assert total["x"] + total["width"] <= start["x"], (
                "[inventory-title-controls] 見出し、件数と登録を重ねず左から表示する"
            )
            assert max(box["y"] for box in (title, total, start)) < min(
                box["y"] + box["height"] for box in (title, total, start)
            ), "[inventory-title-controls] 見出し、件数と登録を重ねず同じ行に表示する"
    return f"{route} {width}px: 検索欄 {field['width']:.1f}px、結果表の表示高さ {ratio:.2%}"


def test_catalog_search_width_after_filter(demo_url: str, request: pytest.FixtureRequest) -> None:
    """公開カタログで検索語・操作を読み直せ、結果表が画面高の70%を保つ。"""
    verify_search_width(demo_url, request, "利用チーム", "APIカタログ", "catalog")


def test_inventory_search_width_after_filter(demo_url: str, request: pytest.FixtureRequest) -> None:
    """提供一覧は320pxと390pxで検索・登録・70%以上の結果表を表示し、操作間隔も狭めない。"""
    verify_search_width(demo_url, request, "提供チーム", "提供するAPI", "inventory")


def verify_search_width(
    demo_url: str, request: pytest.FixtureRequest, role: str, screen: str, route: str
) -> None:
    """どちらの一覧も暗色320pxと明色390pxを実際の検索操作で測る。"""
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
            details = page.locator(".catalog-search summary")
            details.press("Enter")
            panel = page.locator(".catalog-search .disclosure-body")
            expect(panel).to_be_visible()
            bounds = panel.bounding_box()
            assert bounds is not None and bounds["width"] >= width - 36
            if route == "inventory" and width == 320:
                assert_action_spacing(page)
            page.get_by_label("提供環境").select_option("sandbox")
            query.press("Enter")
            expect(page).to_have_url(re.compile(r"environment=sandbox"))
            expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
            expect(details.get_by_text("絞り込み中", exact=True)).to_be_visible()
            expect(page.get_by_label("提供環境")).to_be_hidden()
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
        browser.close()
