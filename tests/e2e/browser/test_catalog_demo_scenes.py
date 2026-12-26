"""合成商品を横断検索し、タグで絞った公開商品を同じ一覧で比較する。"""

import os
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.browser.test_portal import demo_url
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["demo_url"]

TAG = "在庫管理"
FIRST = "在庫確認｜倉庫"
SECOND = "在庫確認｜棚卸"
OTHER = "配送確認｜状況"
VIEWS = (
    pytest.param(390, "light", id="mobile-light", marks=pytest.mark.case_detail("390pxの明色")),
    pytest.param(390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色")),
    pytest.param(1280, "light", id="standard-light", marks=pytest.mark.case_detail("1280pxの明色")),
    pytest.param(1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("1280pxの暗色")),
    pytest.param(1440, "light", id="wide-light", marks=pytest.mark.case_detail("1440pxの明色")),
    pytest.param(1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色")),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


def publish_comparison_data(url: str) -> None:
    """タグが一致する公開商品を二件と、別タグの対照商品一件を用意する。"""
    with httpx.Client(base_url=url, trust_env=False, timeout=20) as api:
        provider, consumer = (headers(api, actor) for actor in ("provider", "consumer"))
        for index, (name, tag, env) in enumerate(
            ((FIRST, TAG, "sandbox"), (SECOND, TAG, "production"), (OTHER, "在庫管理別", "sandbox"))
        ):
            body = {
                **FORM,
                "name": name,
                "slug": f"filter-demo-{index}",
                "tags": [tag],
                "targets": {env: FORM["targets"][env]},
            }
            product = api.post("/api/apis", headers=provider, json=body).raise_for_status().json()
            path = "/api/apis/" + product["id"]
            publish_asset(api, path, provider).raise_for_status()
            if index == 0:
                approval = (
                    api.post(
                        path + "/requests",
                        headers=consumer,
                        json={"project": "finance", "environment": env, "reason": "在庫管理を照合"},
                    )
                    .raise_for_status()
                    .json()
                )
                api.post(
                    "/api/requests/" + approval["id"],
                    headers=provider,
                    json={"action": "approve", "revision": approval["revision"], "reason": "用途確認"},
                ).raise_for_status()


@pytest.mark.parametrize(("width", "mode"), VIEWS)
def test_catalog_demo_search_tags_comparison(
    demo_url: str, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """ヘッダーの候補、完全一致タグだけの二件と、それぞれの提供環境・利用状態を実表示で照合する。"""
    publish_comparison_data(demo_url)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.goto(demo_url)
        page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
        page.get_by_role("combobox", name="表示モード").select_option(mode)
        navigate(page, "APIカタログ")
        table = page.get_by_role("table", name="API一覧")
        rows = table.locator("tbody").get_by_role("row")
        expect(rows).to_have_count(3)

        field = page.get_by_label("画面・API・マニュアルを検索")
        field.fill("確認")
        panel = page.locator("#global-suggestions")
        candidate = panel.locator('a[href^="#/api/"]').filter(has_text=FIRST)
        expect(candidate).to_be_visible()
        expect(panel.locator('a[href^="#/guide/"]').first).to_be_visible()
        field.press("ArrowDown")
        expect(panel.locator("a:focus")).to_have_count(1)
        capture_scene(request.node, page, 436, 0, "consumer", field)
        capture_image(
            request.node,
            request.node.name,
            page,
            "catalog-demo-header",
            "同じ入力の公開商品とガイドの候補",
        )
        field.press("Escape")
        expect(panel).to_be_hidden()

        disclosure = page.locator(".catalog-search .list-disclosure summary")
        disclosure.press("Enter")
        tag = page.get_by_label("タグ", exact=True)
        expect(tag).to_be_visible()
        tag.select_option(TAG)
        expect(tag).to_have_value(TAG)
        capture_scene(request.node, page, 436, 9, "consumer", tag)
        with page.expect_response(
            lambda response: (
                urlsplit(response.url).path == "/api/catalog-page"
                and parse_qs(urlsplit(response.url).query).get("tag") == [TAG]
            )
        ) as filtered:
            page.get_by_role("textbox", name="キーワードで検索").press("Enter")
        assert filtered.value.ok
        assert {item["name"] for item in filtered.value.json()["items"]} == {FIRST, SECOND}
        expect(rows).to_have_count(2)
        expect(rows.filter(has_text=OTHER)).to_have_count(0)

        region = page.get_by_role("region", name="API一覧", exact=True)
        region.evaluate("el => el.scrollLeft = el.scrollWidth")
        for name, env, in_use in ((FIRST, "検証", True), (SECOND, "本番", False)):
            row = rows.filter(has=page.get_by_role("link", name=name, exact=True))
            expect(row.get_by_role("cell", name="supply", exact=True)).to_be_visible()
            env_cell = row.get_by_role("cell", name=env, exact=True)
            env_cell.evaluate("el => el.scrollIntoView({block: 'nearest', inline: 'start'})")
            expect(env_cell).to_be_in_viewport()
            status = "利用中" if in_use else "申請なし"
            expect(row.get_by_text(status, exact=True).filter(visible=True)).to_be_in_viewport()
        capture_scene(
            request.node,
            page,
            436,
            13,
            "consumer",
            rows.get_by_text("利用中", exact=True).filter(visible=True),
        )
        capture_image(
            request.node,
            request.node.name,
            page,
            "catalog-demo-compared",
            "タグで絞った二件の提供環境と利用状態を同じ一覧で比較",
        )
        browser.close()
