"""カタログの表示件数を切り替え、全体件数と現在のページを見分ける。"""

import os
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.e2e.browser.test_portal import demo_url
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["demo_url"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("スマートフォン幅の暗色で表示件数を検証する"),
        ),
        pytest.param(
            1440,
            "light",
            id="desktop-light",
            marks=pytest.mark.case_detail("デスクトップ幅の明色で表示件数を検証する"),
        ),
    ],
)
def test_catalog_selects_48_and_resets_page(
    demo_url: str, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """12件から24件に切替え、2ページ目で48件を選ぶと同じ全件数の先頭に戻る。"""
    with httpx.Client(base_url=demo_url.rstrip("/") + "/api/", trust_env=False) as api:
        assert len(seed(api, 3)) == 72
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            page = browser.new_page(viewport={"width": width, "height": 844})
            page.goto(demo_url)
            page.get_by_role("button", name="利用チーム", exact=True).click()
            page.get_by_role("combobox", name="表示モード").select_option(theme)
            navigate(page, "APIカタログ")
            expect(page.get_by_role("heading", name="API一覧（72件）")).to_be_visible()
            table = page.get_by_role("table", name="API一覧")
            rows = table.locator("tbody tr")
            expect(rows).to_have_count(12)
            filters = page.locator(".catalog-search summary")
            size = page.get_by_label("表示件数", exact=True)
            filters.press("Enter")
            size.select_option("24")
            expect(rows).to_have_count(24)
            page.get_by_role("button", name="次へ", exact=True).press("Enter")
            expect(page.get_by_text("25–48 件を表示")).to_be_visible()
            proof = f"catalog-page-sizes/{request.node.callspec.id}"
            capture_image(request.node, proof, page, "catalog-size-before", "24件ずつの2ページ目")

            filters.press("Enter")
            with page.expect_response(
                lambda response: (
                    urlsplit(response.url).path == "/api/catalog-page"
                    and parse_qs(urlsplit(response.url).query).get("size") == ["48"]
                )
            ) as request_48:
                size.select_option("48")
            assert request_48.value.ok
            result = request_48.value.json()
            assert (result["page"], result["page_size"], result["total"], len(result["items"])) == (
                1,
                48,
                72,
                48,
            ), "[catalog-size-resets-page] 表示件数を変えた後は先頭ページ"
            expect(rows).to_have_count(48)
            expect(page.get_by_text("1–48 件を表示")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            capture_image(request.node, proof, page, "catalog-size-after", "48件ずつの先頭ページ")
            page.get_by_role("button", name="次へ", exact=True).press("Enter")
            expect(rows).to_have_count(24)
            expect(page.get_by_text("49–72 件を表示")).to_be_visible()
        finally:
            browser.close()
