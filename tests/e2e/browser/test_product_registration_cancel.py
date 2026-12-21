"""新規登録を中止して、提供一覧の同じ検索結果に戻ることを検証する。"""

import os
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Dialog, Request, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import CAPTURE_WIDTHS


def test_product_registration_cancel_restores_inventory(
    tmp_path: Path, request: pytest.FixtureRequest
) -> None:
    """三つの場面撮影幅の明暗と320px暗色で、入力保持と中止後の復帰を確かめる。"""
    for width, mode in (
        (320, "dark"),
        (390, "dark"),
        (1440, "light"),
        (390, "light"),
        (1440, "dark"),
        (1280, "light"),
        (1280, "dark"),
    ):
        isolated = tmp_path / f"{width}-{mode}"
        isolated.mkdir()
        verify_registration_cancel(isolated, request, width, mode)


def verify_registration_cancel(
    tmp_path: Path, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """入力破棄を拒否すると編集を継続でき、承認すると更新せず元の検索結果に戻る。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'cancel.db'}"}
    with serve_portal(env) as url, sync_playwright() as pw:
        with httpx.Client(base_url=url + "/api/", trust_env=False) as api:
            seed(api, 1)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 640 if width == 320 else 850})
        page.goto(url)
        page.get_by_role("button", name="提供チーム", exact=True).click(timeout=30000)
        page.get_by_role("combobox", name="表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        navigate(page, "提供するAPI")
        query = page.get_by_label("キーワードで検索")
        query.fill("札幌")
        filters = page.locator(".catalog-search summary")
        filters.click()
        environment = page.get_by_label("提供環境")
        environment.select_option("sandbox")
        query.press("Enter")
        expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
        page.get_by_role("button", name="次へ", exact=True).click()
        expect(page.get_by_text("2 / 2 ページ")).to_be_visible()
        filters.click()
        expect(environment).to_have_value("sandbox")
        origin = page.url
        table = page.get_by_role("table", name="API一覧")
        rows = table.get_by_role("row").all_inner_texts()
        writes: list[str] = []

        def observe(outgoing: Request) -> None:
            path = urlsplit(outgoing.url).path
            if (
                path.startswith("/api/")
                and path != "/api/auth/session"
                and outgoing.method in {"POST", "PUT", "PATCH", "DELETE"}
            ):
                writes.append(f"{outgoing.method} {path}")

        page.on("request", observe)
        entry = page.get_by_role("button", name="APIを登録", exact=True)
        entry.press("Enter")
        expect(page).to_have_url(f"{url}/#/register")
        expect(page.get_by_role("link", name="提供するAPIへ戻る")).to_have_attribute(
            "href", "#" + origin.partition("#")[2]
        )
        name = page.locator("#name")
        name.fill("保存しない在庫API")
        page.locator("#api-slug").fill("cancelled-stock")
        cancel = page.get_by_role("link", name="キャンセル", exact=True)
        dialogs: list[str] = []

        def confirm(dialog: Dialog) -> None:
            dialogs.append(dialog.message)
            if len(dialogs) == 1:
                dialog.dismiss()
            else:
                dialog.accept()

        page.on("dialog", confirm)
        with page.expect_event("dialog"):
            cancel.press("Enter")
        expect(page).to_have_url(f"{url}/#/register")
        expect(name).to_have_value("保存しない在庫API")
        if width in CAPTURE_WIDTHS.values():
            capture_scene(request.node, page, 444, 3, "provider", cancel)
        with page.expect_event("dialog"):
            cancel.press("Enter")
        assert len(dialogs) == 2
        expect(page, "[registration-cancel-origin]").to_have_url(origin)
        expect(entry, "[registration-cancel-focus]").to_be_focused()
        if width == 320:
            # 同じ操作を現在地の横と見出しの横で使い、表示が切り替わってもフォーカスを失わない。
            for height in (844, 640):
                page.set_viewport_size({"width": width, "height": height})
                expect(entry).to_be_focused()
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        expect(query).to_have_value("札幌")
        expect(environment).to_be_visible()
        expect(environment).to_have_value("sandbox")
        expect(page.get_by_text("2 / 2 ページ")).to_be_visible()
        assert table.get_by_role("row").all_inner_texts() == rows
        assert writes == []
        if width in CAPTURE_WIDTHS.values():
            capture_scene(request.node, page, 444, 6, "provider", entry)
        primary = mode == ("dark" if width <= 390 else "light")
        capture_image(
            request.node,
            "publication",
            page,
            f"registration-cancel-{width}" + ("" if primary else f"-{mode}"),
            "登録を中止して元の提供一覧に復帰",
        )
        if width == 1440 and primary:
            direct = browser.new_page()
            direct.goto(f"{url}/#/register")
            direct.get_by_role("button", name="提供チーム", exact=True).click(timeout=30000)
            back = direct.get_by_role("link", name="キャンセル", exact=True)
            expect(back).to_have_attribute("href", "#/inventory")
            back.press("Enter")
            expect(direct).to_have_url(f"{url}/#/inventory")
            expect(direct.get_by_label("キーワードで検索")).to_have_value("")
            direct.close()
        browser.close()
