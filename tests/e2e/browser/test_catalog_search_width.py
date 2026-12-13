"""狭い画面の一覧で、フィルター適用後も入力と操作を同時に確認する。"""

import os
import re

import httpx
import pytest
from playwright.sync_api import Page, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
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
    assert submit["height"] >= 44 and disclosure["height"] >= 44
    assert (
        field["x"] + field["width"] <= submit["x"] and submit["x"] + submit["width"] <= disclosure["x"]
    )
    table = page.get_by_role("table", name="API一覧")
    expect(table.locator("tbody tr")).to_have_count(12)
    expect(page.get_by_label("提供環境")).to_be_hidden()
    ratio = visible_table_ratio(table)
    if route == "catalog":
        assert ratio >= 0.70, f"[catalog-compact-results] {route} {width}px: {ratio:.3f}"
    return f"{route} {width}px: 検索欄 {field['width']:.1f}px、結果表の表示高さ {ratio:.2%}"


@pytest.mark.parametrize(
    ("role", "screen", "route"),
    [
        pytest.param(
            "利用チーム",
            "APIカタログ",
            "catalog",
            id="catalog",
            marks=pytest.mark.case_detail("利用者の公開カタログ"),
        ),
        pytest.param(
            "提供チーム",
            "提供するAPI",
            "inventory",
            id="inventory",
            marks=pytest.mark.case_detail("提供者自身の一覧"),
        ),
    ],
)
def test_catalog_search_width_after_filter(
    demo_url: str, request: pytest.FixtureRequest, role: str, screen: str, route: str
) -> None:
    """320・390pxで検索欄と条件を読み直せ、公開カタログは表の高さ70%も維持する。"""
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
                f"{width}pxの{screen}で入力済み検索語と条件を確認",
            )
            page.goto(f"{demo_url.rstrip('/')}/#/{route}")
        browser.close()
