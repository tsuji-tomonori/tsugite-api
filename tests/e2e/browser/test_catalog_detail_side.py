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


def test_catalog_detail_uses_full_width(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """一覧と共有リンクのどちらから開いても詳細を全幅に表示し、戻ると最新の絞り込み結果に復帰する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'catalog.db'}"}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        with httpx.Client(base_url=url + "/api/", trust_env=False) as setup:
            seed(setup, 1)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(url)
        page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
        navigate(page, "APIカタログ")
        reads: list[str] = []
        page.on(
            "request", lambda req: reads.append(req.url) if "/api/catalog-page?" in req.url else None
        )
        for width, mode in ((390, "dark"), (1440, "light")):
            page.set_viewport_size({"width": width, "height": 844})
            page.get_by_role("combobox", name="表示モード").select_option(mode)
            query = page.get_by_label("キーワードで検索")
            query.fill("札幌")
            page.get_by_label("提供環境").select_option("sandbox")
            query.press("Enter")
            expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
            page.get_by_role("button", name="次へ", exact=True).press("Enter")
            expect(page.get_by_text("2 / 2 ページ")).to_be_visible()
            origin = page.url
            choices = page.get_by_role("table", name="API一覧").locator("tbody .asset-title")
            selected = choices.first
            selected_path, name = selected.get_attribute("href"), selected.inner_text()
            assert selected_path
            all_paths = choices.evaluate_all("links => links.map(link => link.getAttribute('href'))")
            if width == 1440:
                removed = all_paths.pop().split("/")[-1]
                api.put(
                    "/api/apis/" + removed + "/publication",
                    headers=headers(api, "provider"),
                    params={"published": False},
                ).raise_for_status()
            reads.clear()
            selected.press("Enter")
            expect(page.get_by_role("heading", name=name, level=1, exact=True)).to_be_visible()
            assert page.locator(".content > .page-heading h1").count() == 1, "[catalog-detail-heading]"
            expect(page.locator(".content h1")).to_have_count(1)
            expect(page).to_have_url(url + "/" + selected_path)
            expect(page.get_by_role("navigation", name="検索結果", exact=True)).to_have_count(0)
            assert page.locator(".content .paired-list, .content .catalog-search").count() == 0, (
                "[catalog-detail-only] 詳細に一覧を生成しない"
            )
            expect(page.locator(".product-description")).to_be_visible()
            operations = page.locator("#api-operations")
            expect(operations).to_be_visible()
            assert operations.evaluate("""el => {
                const main = el.closest('.content'), css = getComputedStyle(main)
                const available = main.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight)
                return Math.abs(available - el.getBoundingClientRect().width) <= 1
            }"""), "[catalog-detail-full-width] API仕様に本文の横幅を使う"
            assert not reads, "[catalog-detail-no-search] 一覧は戻るまで読み直さない"
            capture_image(
                request.node,
                "catalog-detail-side",
                page,
                "catalog-detail-mobile" if width == 390 else "catalog-detail-desktop",
                f"{width}pxで選択した商品とAPI仕様を表示",
            )
            back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
            expect(back).to_have_attribute("href", "#" + origin.partition("#")[2])
            back.press("Enter")
            expect(page).to_have_url(origin)
            expect(page.get_by_role("link", name=name, exact=True)).to_be_focused()
            expect(query).to_have_value("札幌")
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            expect(page.get_by_label("提供環境")).to_have_value("sandbox")
            assert len(reads) == 1
            assert (
                choices.evaluate_all("links => links.map(link => link.getAttribute('href'))")
                == all_paths
            ), "[catalog-detail-fresh-results] 復帰後に掲載停止した商品を含めない"
            if width == 390:
                page.get_by_role("button", name="条件をクリア", exact=True).click()
                expect(page.get_by_role("heading", name="API一覧（24件）")).to_be_visible()
                expect(query).to_have_value("")
        page.close()
        # 一覧の履歴がない新しいセッションから、同じ商品の共有リンクを開く。
        direct = browser.new_page(viewport={"width": 1440, "height": 844})
        direct.goto(url + "/" + selected_path)
        direct.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
        expect(direct.get_by_role("heading", name=name, level=1, exact=True)).to_be_visible()
        expect(direct.get_by_role("navigation", name="検索結果", exact=True)).to_have_count(0)
        browser.close()
