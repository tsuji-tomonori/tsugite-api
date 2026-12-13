"""API仕様を読むだけで、公開済みの商品固有のパラメーター例を比較する。"""

import json
import re
from typing import Any
from urllib.parse import urlsplit

import pytest
import yaml
from playwright.sync_api import Locator, Route, expect

from packages.tools.demo.seed_marketplace import CATALOG, offer
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers, publish_asset
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def open_operation(summaries: Locator, path: str) -> Locator:
    """キーボードで操作を開き、フォーカスが操作名に残ることを確認する。"""
    summary = summaries.filter(has_text=re.compile(r"^GET " + re.escape(path) + r"(?:\s|$)"))
    item = summary.locator("..")
    if item.evaluate("el => el.open"):
        summary.press("Enter")
        expect(item).to_have_js_property("open", False)
    summary.press("Enter")
    expect(item).to_have_js_property("open", True)
    expect(summary).to_be_focused()
    return item


def check_columns(operation: Locator, width: int) -> None:
    """広い画面では仕様と確認欄が横に並び、狭い画面では重ならず縦に並ぶ。"""
    boxes = operation.evaluate("""operation => {
        const definition = operation.querySelector(".operation-definition").getBoundingClientRect();
        const consoleBox = operation.querySelector(".operation-console").getBoundingClientRect();
        return [definition.width > 0, consoleBox.width > 0, definition.right <= consoleBox.left,
            definition.bottom <= consoleBox.top, document.documentElement.scrollWidth];
    }""")
    assert boxes[0] and boxes[1] and boxes[2 if width >= 1000 else 3]
    assert boxes[4] == width


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅のライト表示")
        ),
        pytest.param(
            1440, "dark", id="desktop-dark", marks=pytest.mark.case_detail("通常幅のダーク表示")
        ),
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("スマートフォン幅のライト表示"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("スマートフォン幅のダーク表示")
        ),
    ],
)
def test_public_docs_parameter_examples_before_approval(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """未承認の公開仕様だけから、倉庫在庫と返品査定で異なる例・型・申請先を確認できる。"""
    api, page, capture = portal_session
    owner, admin = (headers(api, role) for role in ("provider", "admin"))
    products: tuple[tuple[str, str, str, str, str, int, set[str]], ...] = (
        (
            "warehouse-stock",
            "倉庫在庫",
            "/items/{sku}",
            "TS-01",
            "/low-stock",
            12,
            {"sku", "stock"},
        ),
        (
            "return-grading",
            "返品査定",
            "/appraisals/{return_id}",
            "R01",
            "/budget-resales",
            800,
            {"return_id", "grade", "disposition", "resale_yen"},
        ),
    )
    published: dict[str, str] = {}
    for slug, *_ in products:
        sample = next(row for row in CATALOG if row["slug"] == slug)
        asset = api.post("/api/apis", headers=owner, json=offer(sample)).raise_for_status().json()
        published[slug] = asset["id"]
        publish_asset(api, "/api/apis/" + asset["id"], owner, admin).raise_for_status()

    base = str(api.base_url).rstrip("/")
    page.set_viewport_size({"width": width, "height": 920})
    external: list[str] = []

    def block_external(route: Route) -> None:
        """ローカルポータル以外への通信を発生させない。"""
        if route.request.url.startswith(base + "/"):
            route.continue_()
        else:
            external.append(route.request.url)
            route.abort()

    http = re.compile(r"^https?://")
    page.route(http, block_external)
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    writes: list[tuple[str, str]] = []
    invoked: list[str] = []

    def record(request: Any) -> None:
        """仕様を読む操作が、発行や呼び出しに進まないことを記録する。"""
        path = urlsplit(request.url).path
        if path.startswith("/api/") and request.method != "GET":
            writes.append((request.method, path))
        if path.startswith("/api/invoke/"):
            invoked.append(path)

    page.on("request", record)
    navigate(page, "APIカタログ")
    for slug, title, path, entered, limits_path, limit, schema_fields in products:
        search = page.get_by_label("キーワードで検索")
        search.fill(title)
        with page.expect_response("**/api/catalog-page?*") as filtered:
            search.press("Enter")
        assert filtered.value.ok
        expect(page).to_have_url(re.compile(r"#/catalog\?q="))
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        product = page.get_by_role("table", name="API一覧").get_by_role("link", name=title, exact=True)
        key = published[slug]
        with page.expect_response(base + "/api/apis/" + key) as loaded:
            product.press("Enter")
        assert loaded.value.ok
        visible_spec = loaded.value.json()["spec"]
        visible_param = visible_spec["paths"][path]["get"]["parameters"][0]
        assert visible_param["example"] == entered and visible_param["schema"]["type"] == "string"
        operation_list = page.locator(".doc-operation > summary")
        expect(operation_list).to_have_count(6)
        operation = open_operation(operation_list, path)
        definition = operation.locator(".operation-definition")
        check_columns(operation, width)
        expect(
            definition.get_by_text(f"入力例　{entered}", exact=True), "[docs-public-parameter-example]"
        ).to_be_visible()
        console = operation.locator(".operation-console")
        expect(console).to_contain_text("呼び出しには利用申請の承認が必要です。")
        expect(console.get_by_role("button", name="認証して実行")).to_have_count(0)
        expected_env = "production" if slug == "warehouse-stock" else "sandbox"
        expect(console.get_by_role("link", name=re.compile("の利用申請$"))).to_have_attribute(
            "href", f"#/apply/{key}?env={expected_env}"
        )
        disclosure = definition.get_by_text("application/json のスキーマ", exact=True).first
        disclosure.press("Enter")
        schema = json.loads(disclosure.locator("..").locator("pre").inner_text())
        assert set(schema["properties"]) == schema_fields
        definition.get_by_text("模擬実行（送信しない）", exact=True).press("Enter")
        expect(definition.get_by_text(re.compile("^HTTP 200"))).to_be_visible()
        capture(page, slug + "-public-path-example", title + "の公開仕様にある識別子の例と応答の型")

        operation.locator(":scope > summary").press("Enter")
        expect(operation).to_have_js_property("open", False)
        limit_param = visible_spec["paths"][limits_path]["get"]["parameters"][0]
        assert limit_param["example"] == limit and limit_param["schema"]["type"] == "integer"
        range_definition = open_operation(operation_list, limits_path).locator(".operation-definition")
        expect(range_definition.get_by_text(f"入力例　{limit}", exact=True)).to_be_visible()
        capture(page, slug + "-public-limit-example", title + "の公開仕様にある上限の数値例")
        with page.expect_download() as download:
            page.get_by_role("button", name="OpenAPI定義をダウンロード（YAML）", exact=True).click()
        assert download.value.url.startswith("blob:" + base + "/")
        assert download.value.suggested_filename == title + ".openapi.yaml"
        assert yaml.safe_load(download.value.path().read_text(encoding="utf-8")) == visible_spec
        page.get_by_role("link", name="APIカタログへ戻る", exact=True).press("Enter")
        expect(search).to_have_value(title)
    assert not external and not writes and not invoked
