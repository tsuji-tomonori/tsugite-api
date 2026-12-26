"""公開カタログの狭幅比較と、商品詳細を開いた後の同じ列への復帰を検証する。"""

import os
from datetime import datetime
from time import sleep
from zoneinfo import ZoneInfo

import httpx
import pytest
from playwright.sync_api import Locator, Page, expect, sync_playwright

from tests.e2e.browser.test_portal import demo_url
from tests.support.catalog import FORM, approved, headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene

__all__ = ["demo_url"]


def left_edge(item: Locator) -> float:
    """横スクロール前後で同じAPI名の実表示位置を計測する。"""
    return float(item.evaluate("el => el.getBoundingClientRect().left"))


def environment_cell(row: Locator) -> Locator:
    """個別に展開せず提供元・環境・利用状態を同じ行で比較できる。"""
    control = row.get_by_role("cell", name="検証、本番")
    if row.page.viewport_size["width"] <= 390:
        control.evaluate("el => el.scrollIntoView({block: 'nearest', inline: 'start'})")
    expect(control).to_be_in_viewport()
    expect(row.get_by_role("cell", name="supply", exact=True)).to_be_visible()
    expect(row.get_by_text("利用中", exact=True).filter(visible=True)).to_be_in_viewport()
    assert (
        left_edge(control)
        >= row.get_by_role("rowheader").evaluate("el => el.getBoundingClientRect().right") - 1
    )
    return control


def compare_and_return(page: Page, region: Locator, row: Locator, width: int) -> str:
    """表をキーボードで動かしてもAPI名は固定され、詳しい画面から同じ横位置へ戻れる。"""
    product = row.get_by_role("rowheader").get_by_role("link", name="在庫", exact=True)
    region.evaluate("el => el.scrollLeft = 0")
    original = left_edge(product)
    client, scroll = region.evaluate("el => [el.clientWidth, el.scrollWidth]")
    summary = page.locator(".catalog-search summary")
    summary.focus()
    page.keyboard.press("Tab")
    expect(region).to_be_focused()
    page.keyboard.press("ArrowRight")
    page.wait_for_function("document.querySelector('.catalog-comparison').scrollLeft > 0")
    # 矢印キーによる慣性スクロールが終わってから、列の比較と復帰位置を測る。
    region.evaluate("""async el => {
        let last = -1;
        while (el.scrollLeft !== last) {
            last = el.scrollLeft;
            await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        }
    }""")
    end = region.evaluate("el => { el.scrollLeft = el.scrollWidth; return el.scrollLeft; }")
    assert abs(left_edge(product) - original) <= 1, f"[catalog-name-sticky] {width}px"
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth && scrollX === 0")
    environment_cell(row)
    region.evaluate("el => el.scrollLeft = el.scrollWidth")
    product.focus()
    expect(product).to_be_focused()
    offset = region.evaluate("el => el.scrollLeft")
    assert offset == end > 0, f"[catalog-return-horizontal] {width}px: {end}→{offset}"
    origin = page.url
    product.press("Enter")
    expect(page.get_by_role("heading", name="在庫", exact=True).first).to_be_visible()
    page.get_by_role("link", name="APIカタログへ戻る", exact=True).press("Enter")
    expect(page).to_have_url(origin)
    expect(product).to_be_focused()
    assert region.evaluate("el => el.scrollLeft") == offset, f"[catalog-return-horizontal] {width}px"
    assert abs(left_edge(product) - original) <= 1
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth && scrollX === 0")
    return f"{width}px: 表幅{client}/{scroll}px、横位置{offset}pxから復帰、API名の左端{original}px"


def test_mobile_catalog_comparison(demo_url: str, request: pytest.FixtureRequest) -> None:
    """320px・390pxの明暗で列を比較し、PCと同じ列名・商品の詳細・状態を保つ。"""
    with httpx.Client(base_url=demo_url, trust_env=False) as api:
        provider, consumer = (headers(api, role) for role in ("provider", "consumer"))
        approved(api, provider, consumer)
        # APIは秒まで表示する。合成商品の更新日時を別の秒にして、列の取り違えを検出する。
        sleep(1.1)
        second = (
            api.post(
                "/api/apis",
                headers=provider,
                json={**FORM, "name": "配送", "slug": "shipping-stock", "tags": ["配送照合"]},
            )
            .raise_for_status()
            .json()
        )
        publish_asset(api, "/api/apis/" + second["id"], provider).raise_for_status()
        products = api.get("/api/catalog-page", headers=consumer).raise_for_status().json()["items"]
    expected = {
        product["name"]: (
            "".join(product["tags"]) if product["tags"] else "",
            datetime.fromisoformat(product["updated_at"])
            .astimezone(ZoneInfo("Asia/Tokyo"))
            .strftime("%Y/%m/%d %H:%M:%S JST"),
        )
        for product in products
    }
    assert set(expected) == {"在庫", "配送"}
    assert expected["在庫"][0] != expected["配送"][0]
    assert expected["在庫"][1] != expected["配送"][1]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, timezone_id="Asia/Tokyo")
        page.goto(demo_url)
        page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
        navigate(page, "APIカタログ")
        region = page.get_by_role("region", name="API一覧", exact=True)
        table = region.get_by_role("table", name="API一覧", exact=True)
        rows = table.locator("tbody").get_by_role("row")
        expect(rows).to_have_count(2)
        row = rows.filter(has=page.get_by_role("link", name="在庫", exact=True))

        def check_row_values() -> None:
            for title, (tags, updated) in expected.items():
                result = rows.filter(has=page.get_by_role("link", name=title, exact=True))
                tag_line = result.locator(".catalog-tags .tag-label")
                if tags:
                    expect(tag_line, "[catalog-row-tags]").to_have_text(tags)
                else:
                    expect(tag_line, "[catalog-row-tags]").to_have_count(0)
                expect(result.locator(".catalog-update"), "[catalog-row-updated]").to_have_text(updated)

        theme = page.get_by_role("combobox", name="表示モード")
        for width in (320, 390, 1280, 1440):
            page.set_viewport_size({"width": width, "height": 900})
            for mode, color in (("light", "rgb(255, 255, 255)"), ("dark", "rgb(27, 36, 53)")):
                theme.select_option(mode)
                if width == 390:
                    region.evaluate("el => el.scrollLeft = 0")
                    search = page.get_by_label("キーワードで検索")
                    expect(search).to_be_in_viewport()
                    expect(rows.first).to_be_in_viewport()
                    capture_scene(request.node, page, 436, 16.5, "consumer", search)
                if width <= 390:
                    client, scroll, overflow = region.evaluate(
                        "el => [el.clientWidth, el.scrollWidth, getComputedStyle(el).overflowX]"
                    )
                    assert scroll > client and overflow in ("auto", "scroll"), (
                        f"[catalog-internal-scroll] {width}px {client}/{scroll}px、横スクロール：{overflow}"
                    )
                expect(table.get_by_role("columnheader")).to_have_text(
                    [
                        "商品・用途",
                        "タグ",
                        "提供元",
                        "環境",
                        *(["利用状態"] if width >= 1280 else []),
                        "更新日",
                    ]
                )
                expect(row.get_by_role("rowheader")).to_contain_text("在庫")
                assert 'table "API一覧"' in table.aria_snapshot()
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                expect(region).to_have_accessible_description(
                    "画面に収まらない列は横にスクロールできます。"
                )
                hint = table.get_by_role("columnheader", name="商品・用途", exact=True)
                arrow = hint.evaluate("el => getComputedStyle(el, '::after').content")
                if width >= 1280:
                    assert arrow == "none"
                    assert region.evaluate("el => el.scrollWidth === el.clientWidth")
                    expect(row.get_by_role("rowheader")).to_have_css("position", "static")
                else:
                    assert "↔" in arrow
                    expect(row.get_by_role("rowheader")).to_have_css("background-color", color)
                    measurement = compare_and_return(page, region, row, width)
                    request.node.user_properties.append(("finding", f"{mode} {measurement}"))
                if width in (390, 1440):
                    end = region.evaluate("el => el.scrollLeft")
                    region.evaluate("el => el.scrollLeft = 0")
                    check_row_values()
                    if width == 390:
                        assert end > 0
                        region.evaluate("(el, end) => el.scrollLeft = end", end)
                        check_row_values()
                control = environment_cell(row)
                if width == 390:
                    assert region.evaluate("el => el.scrollLeft") > 0
                    capture_scene(request.node, page, 436, 19.5, "consumer", control)
                capture_image(
                    request.node,
                    "catalog-comparison",
                    page,
                    f"catalog-compare-{width}-{mode}",
                    f"{width}px・{mode}の公開カタログ。合成データによる比較検証",
                )
        browser.close()
