"""商品詳細を確認した後、元の一覧の同じ行から作業を再開できることを検証する。"""

import os
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Locator, Page, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


def expect_restored(page: Page, link: Locator, origin: str, scroll: float, top: float) -> None:
    """同じ一覧、条件、ページ、行の位置とフォーカスに戻ったことを確認する。"""
    expect(page).to_have_url(origin)
    expect(page.get_by_label("キーワードで検索")).to_have_value("札幌")
    expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
    expect(page.get_by_text("2 / 2 ページ")).to_be_visible()
    expect(link, "[catalog-return-focus]").to_be_focused()
    expect(page.get_by_label("提供環境")).to_be_visible()
    expect(page.get_by_label("提供環境")).to_have_value("sandbox")
    assert abs(page.evaluate("scrollY") - scroll) <= 2, (
        "[catalog-return-scroll] 元のスクロール位置に戻る"
    )
    assert abs(link.evaluate("el => el.getBoundingClientRect().top") - top) <= 2


def expect_direct_detail_return(page: Page, url: str, detail: str) -> None:
    """共有URLを直接開いた場合は、通常の一覧に戻り、別タブの行を選ばない。"""
    page.goto(url + "/" + detail)
    page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    expect(back).to_have_attribute("href", "#/catalog")
    back.press("Enter")
    expect(page).to_have_url(url + "/#/catalog")
    expect(page.get_by_role("heading", name="API一覧（24件）")).to_be_visible()
    expect(page.get_by_label("キーワードで検索")).to_have_value("")
    expect(page.get_by_role("table", name="API一覧").get_by_role("link").first).not_to_be_focused()


def test_catalog_detail_restores_list_position(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """PCと390pxで検索結果の2ページ目からEnterで詳細を開き、戻ると同じ行と位置に復帰する。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'return.db'}"}
    with serve_portal(env) as url, sync_playwright() as pw:
        with httpx.Client(base_url=url + "/api/", trust_env=False) as api:
            seed(api, 1)
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM_PATH") or None,
            args=["--no-zygote", "--disable-gpu", "--disable-software-rasterizer"],
        )
        for width, role, screen, path in (
            (1440, "利用チーム", "APIカタログ", "catalog"),
            (390, "利用チーム", "APIカタログ", "catalog"),
            (390, "提供チーム", "提供するAPI", "inventory"),
        ):
            page = browser.new_page(viewport={"width": width, "height": 720})
            page.goto(url)
            page.get_by_role("button", name=role, exact=True).click(timeout=30000)
            navigate(page, screen)
            query = page.get_by_label("キーワードで検索")
            query.fill("札幌")
            page.get_by_label("提供環境").select_option("sandbox")
            query.press("Enter")
            expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
            page.get_by_role("button", name="次へ", exact=True).click()
            expect(page.get_by_text("2 / 2 ページ")).to_be_visible()
            row = page.get_by_role("table", name="API一覧").get_by_role("row").nth(5)
            name = row.get_by_role("link").inner_text()
            link = page.get_by_role("link", name=name, exact=True)
            # 常時表示の条件が一行に収まる場合でも、スクロール済みの位置を復元させる。
            link.evaluate("el => el.scrollIntoView({block: 'center'})")
            link.focus()
            origin, detail = page.url, link.get_attribute("href")
            assert detail is not None and detail.startswith("#/api/")
            scroll = page.evaluate("scrollY")
            top = link.evaluate("el => el.getBoundingClientRect().top")
            assert scroll > 100 and 0 <= top < 720
            storage_keys = "() => [Object.keys(localStorage).sort(), Object.keys(sessionStorage).sort()]"
            before_keys = page.evaluate(storage_keys)
            link.press("Enter")
            expect(page).to_have_url(url + "/" + detail)
            back = page.get_by_role("link", name=screen + "へ戻る", exact=True)
            expect(back).to_have_attribute("href", "#" + origin.partition("#")[2])
            back.press("Enter")
            expect_restored(page, link, origin, scroll, top)
            assert page.evaluate(storage_keys) == before_keys
            assert page.evaluate("history.state === null")
            request.node.user_properties.append(
                (
                    "finding",
                    f"{path} {width}×720px: scrollY {scroll}→{page.evaluate('scrollY')}、同じ行にfocus",
                )
            )
            link.press("Enter")
            expect(back).to_be_visible()
            page.go_back()
            expect_restored(page, link, origin, scroll, top)
            # 全画面の撮影は一時的に表示高を変えるので、両方の復帰位置を測った後に行う。
            capture_image(
                request.node,
                "catalog-return",
                page,
                f"{path}-return-{width}",
                f"{width}pxの{screen}で2ページ目の元の行と検索条件に復帰",
            )
            if path == "inventory":
                link.press("Enter")
                expect(back).to_be_visible()
                other_list = origin.replace("#/inventory", "#/catalog", 1)
                page.goto(other_list)
                expect(page.get_by_role("heading", name="APIカタログ", exact=True)).to_be_visible()
                expect(link).to_be_visible()
                # 他一覧に遅れて復元する処理があっても、描画の次のフレームで見逃さない。
                page.evaluate(
                    "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
                )
                expect(link, "[catalog-other-list-focus]").not_to_be_focused()
                expect(page.get_by_label("提供環境")).to_be_visible()
            if width == 1440:
                direct = browser.new_page()
                try:
                    expect_direct_detail_return(direct, url, detail)
                finally:
                    direct.close()
            page.close()
        browser.close()
