"""提供一覧の二ページ目から編集を開き、同じ行に戻る導線を検証する。"""

import os
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Request, expect, sync_playwright

from packages.tools.demo.seed_marketplace import seed
from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で編集から選んだ行へ戻る"),
        ),
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で編集から選んだ行へ戻る"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅・暗色で編集から選んだ行へ戻る"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色で編集から選んだ行へ戻る"),
        ),
    ],
)
def test_provider_edit_returns_to_selected_inventory_row(
    tmp_path: Path, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """非先頭の商品を編集せずに閉じると、同じ検索・環境・ページと選択行に戻る。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'edit.db'}"}
    with serve_portal(env) as url, sync_playwright() as pw:
        with httpx.Client(base_url=url + "/api/", trust_env=False) as api:
            seed(api, 1)
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 844})
        page.goto(url)
        page.get_by_role("button", name="提供チーム", exact=True).click(timeout=30000)
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        navigate(page, "提供するAPI")
        search = page.get_by_label("キーワードで検索")
        search.fill("札幌")
        filters = page.locator(".catalog-search summary")
        filters.click()
        environment = page.get_by_label("提供環境")
        environment.select_option("sandbox")
        search.press("Enter")
        expect(page.get_by_role("heading", name="API一覧（18件）")).to_be_visible()
        page.get_by_role("button", name="次へ", exact=True).click()
        position = page.get_by_text("2 / 2 ページ")
        expect(position).to_be_visible()
        origin = page.url
        table = page.get_by_role("table", name="API一覧", exact=True)
        rows = table.get_by_role("row").all_inner_texts()
        selected = table.locator("tbody .asset-title").nth(1)
        path = selected.get_attribute("href")
        name = selected.inner_text()
        assert path and path.startswith("#/api/")

        writes: list[str] = []

        def observe(req: Request) -> None:
            uri = urlsplit(req.url).path
            if uri.startswith("/api/") and req.method in {"POST", "PUT", "PATCH", "DELETE"}:
                writes.append(f"{req.method} {uri}")

        page.on("request", observe)
        selected.focus()
        capture_image(
            request.node,
            "publication",
            page,
            f"edit-return-before-{width}-{mode}",
            "提供一覧の二ページ目で、先頭以外の商品を選択",
        )
        selected.press("Enter")
        expect(page).to_have_url(url + "/" + path)
        expect(page.get_by_role("heading", name=name, exact=True, level=1)).to_be_visible()
        page.get_by_role("button", name="内容を編集", exact=True).press("Enter")
        expect(page.locator("#name")).to_have_value(name)
        back = page.get_by_role("link", name="提供するAPIへ戻る", exact=True)
        expect(back, "[inventory-edit-return-origin]").to_have_attribute(
            "href", "#" + origin.partition("#")[2]
        )
        back.press("Enter")
        expect(page, "[inventory-edit-return-origin]").to_have_url(origin)
        expect(position).to_be_visible()
        expect(search).to_have_value("札幌")
        expect(environment).to_have_value("sandbox")
        assert table.get_by_role("row").all_inner_texts() == rows
        recovered = table.get_by_role("link", name=name, exact=True)
        expect(recovered).to_have_attribute("href", path)
        expect(recovered, "[inventory-edit-return-row]").to_be_focused()
        assert writes == []
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        capture_image(
            request.node,
            "publication",
            page,
            f"edit-return-after-{width}-{mode}",
            "編集せず戻ったときの検索結果と同じ選択行",
        )
        browser.close()
