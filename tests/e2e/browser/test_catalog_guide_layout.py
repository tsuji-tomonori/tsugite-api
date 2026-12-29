"""狭幅ガイドの検索手順が独立したブラウザーでも崩れないことを確かめる。"""

import os

import pytest
from playwright.sync_api import expect, sync_playwright

from packages.frontend.src.web_app.content.guide_content import BY_ID
from tests.e2e.browser.test_portal import demo_url
from tests.support.screenshots import capture_image

__all__ = ["demo_url"]


def test_guide_catalog_search_spacing(demo_url: str, request: pytest.FixtureRequest) -> None:
    """狭い記事でも、検索欄と検索ボタンが重ならず、条件欄を下段で確認できる。"""
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 320, "height": 900})
        page.goto(demo_url + "/#/guide/apply")
        page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
        expect(page.get_by_role("heading", name=BY_ID["apply"].title, exact=True)).to_be_visible()
        sample = page.locator(".guide-preview").filter(has=page.locator("[id='guide-1-search']"))
        keyword = sample.locator("[id='guide-1-search']")
        submit = sample.locator(".catalog-actions button")
        filters = sample.locator(".catalog-search .catalog-facets")
        expect(keyword).to_be_visible()
        for width in (320, 390):
            page.set_viewport_size({"width": width, "height": 900})
            field, button, facets = (
                keyword.bounding_box(),
                submit.bounding_box(),
                filters.bounding_box(),
            )
            assert field and button and facets
            assert button["x"] - field["x"] - field["width"] >= 4, "[guide-catalog-search-overlap]"
            assert facets["y"] >= button["y"] + button["height"]
            assert sample.evaluate("el => el.scrollWidth <= el.clientWidth")
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            capture_image(
                request.node, "guide", sample, f"catalog-preview-{width}", f"{width}pxのガイドの検索手順"
            )
        browser.close()
