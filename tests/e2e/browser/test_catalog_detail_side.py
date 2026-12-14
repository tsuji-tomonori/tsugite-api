"""カタログの検索結果から商品の詳細を開く導線を検証する。"""

import os
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


def test_catalog_detail_keeps_current_results(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """広幅では最新の絞り込み一覧と詳細を並べ、狭幅と共有リンクでは詳細だけを表示する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'catalog.db'}"}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        with httpx.Client(base_url=url + "/api/", trust_env=False) as setup:
            seed(setup, 1)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        direct_target = ""
        direct_name = ""
        for width in (390, 1440):
            page = browser.new_page(viewport={"width": width, "height": 844})
            page.goto(url)
            page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
            if width == 390:
                page.get_by_role("combobox", name="表示モード").select_option("dark")
            navigate(page, "APIカタログ")
            query = page.get_by_label("キーワードで検索")
            query.fill("札幌")
            page.locator(".catalog-search summary").press("Enter")
            page.get_by_label("提供環境").select_option("sandbox")
            query.press("Enter")
            expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
            page.get_by_role("button", name="次へ", exact=True).press("Enter")
            expect(page.get_by_text("2 / 2 ページ")).to_be_visible()
            origin = page.url
            choices = page.get_by_role("table", name="API一覧").locator("tbody .asset-title")
            selected, other = choices.nth(0), choices.nth(1)
            selected_path, name = selected.get_attribute("href"), selected.inner_text()
            other_path, other_name = other.get_attribute("href"), other.inner_text()
            assert selected_path and other_path
            all_paths = choices.evaluate_all("links => links.map(link => link.getAttribute('href'))")
            if width == 1440:
                removed = all_paths.pop().split("/")[-1]
                api.put(
                    "/api/apis/" + removed + "/publication",
                    headers=headers(api, "provider"),
                    params={"published": False},
                ).raise_for_status()
            selected.press("Enter")
            expect(page.get_by_role("heading", name=name, level=1, exact=True)).to_be_visible()
            assert page.locator(".content > .page-heading h1").count() == 1, "[catalog-detail-heading]"
            expect(page.locator(".content h1")).to_have_count(1)
            expect(page).to_have_url(url + "/" + selected_path)
            panel = page.get_by_role("navigation", name="検索結果", exact=True)
            if width == 390:
                expect(panel).to_be_hidden()
                capture_image(
                    request.node, "catalog-detail-side", page, "catalog-detail-mobile", "390pxの専用詳細"
                )
            else:
                expect(
                    panel, "[catalog-detail-side] 広幅で検索結果を残して詳細を表示する"
                ).to_be_visible()
                links = panel.get_by_role("link")
                assert (
                    links.evaluate_all("items => items.map(item => item.getAttribute('href'))")
                    == all_paths
                ), "[catalog-detail-fresh-results] 掲載停止した商品を含めない"
                expect(panel.get_by_role("link", name=name, exact=True)).to_have_attribute(
                    "aria-current", "page"
                )
                left = panel.bounding_box()
                detail = page.locator(".catalog-detail-main")
                expect(detail.locator(".product-description")).to_be_visible()
                right = detail.bounding_box()
                assert left and right and left["x"] + left["width"] <= right["x"]
                panel.get_by_role("link", name=other_name, exact=True).press("Enter")
                expect(page).to_have_url(url + "/" + other_path)
                expect(page.get_by_role("heading", name=other_name, level=1, exact=True)).to_be_visible()
                expect(panel.get_by_role("link", name=other_name, exact=True)).to_have_attribute(
                    "aria-current", "page"
                )
                expect(panel.get_by_role("link", name=name, exact=True)).not_to_have_attribute(
                    "aria-current", "page"
                )
                capture_image(
                    request.node,
                    "catalog-detail-side",
                    page,
                    "catalog-detail-desktop",
                    "検索結果と選択した商品",
                )
                name = other_name
                direct_target = other_path
                direct_name = other_name
            back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
            expect(back).to_have_attribute("href", "#" + origin.partition("#")[2])
            back.press("Enter")
            expect(page).to_have_url(origin)
            expect(page.get_by_role("link", name=name, exact=True)).to_be_focused()
            expect(query).to_have_value("札幌")
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            if width == 1440:
                page.route(
                    "**/api/catalog-page?*",
                    lambda route: route.fulfill(status=503, json={"detail": "検証用の一時障害"}),
                    times=1,
                )
                with page.expect_response(
                    lambda response: "/api/catalog-page?" in response.url
                ) as received:
                    selected.press("Enter")
                assert received.value.status == 503
                expect(page).to_have_url(url + "/" + selected_path)
                expect(page.get_by_role("heading", level=1)).to_be_visible()
                expect(panel).to_have_count(0)
                expect(back).to_have_attribute("href", "#" + origin.partition("#")[2])
            page.close()
        direct = browser.new_page(viewport={"width": 1440, "height": 844})
        direct.goto(url + "/" + direct_target)
        direct.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
        expect(direct.get_by_role("heading", name=direct_name, level=1, exact=True)).to_be_visible()
        expect(direct.get_by_role("navigation", name="検索結果", exact=True)).to_have_count(0)
        browser.close()
