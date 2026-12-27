"""倉庫在庫の現在の版を、用途の検索と共有URLの両方から読めることを確かめる。"""

import json
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Page, Request, expect

from packages.tools.demo.seed_marketplace import CATALOG, offer
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import headers, publish_asset
from tests.support.catalog_journey import navigate, open_product_page

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("幅390pxの明色で同じSKU仕様を読む。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("幅390pxの暗色で同じSKU仕様を読む。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で同じSKU仕様を読む。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で同じSKU仕様を読む。"),
        ),
    ],
)
def test_catalog_sku_spec_matches_direct_current_version(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """用途検索と直URLが同じ現在版・SKU仕様を示し、公開条件や履歴の開閉で変わらない。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, name) for name in ("provider", "consumer"))
    form = offer(next(item for item in CATALOG if item["slug"] == "warehouse-stock"))
    form["offers"] = {"production": {"route": "provider", "terms": "旧版の在庫照会条件"}}
    resource, first = publish(api, owner, form)
    operation = form["spec"]["paths"]["/items/{sku}"]["get"]
    operation["parameters"][0]["example"] = "SKU-CURRENT"
    form["spec"]["info"]["version"] = "2.0.0"
    terms = "新しい利用条件：架空のSKUだけを確認する"
    form["offers"]["production"]["terms"] = terms
    api.put(
        resource, headers=owner, params={"revision": first["revision"]}, json=form
    ).raise_for_status()
    publish_asset(api, resource, owner).raise_for_status()
    asset = api.get(resource, headers=consumer).raise_for_status().json()
    assert asset["id"] == first["id"] and asset["spec"]["info"]["version"] == "2.0.0"
    assert "棚卸しと引当" not in asset["name"]
    writes: list[tuple[str, str]] = []

    def observe_read_only(view: Page) -> None:
        def record(request: Request) -> None:
            path = urlsplit(request.url).path
            if request.method not in ("GET", "HEAD") and path != "/api/demo/consumer":
                writes.append((request.method, path))

        view.on("request", record)

    def observe(view: Page, source: str) -> None:
        expect(view.get_by_role("heading", name=asset["name"], level=1, exact=True)).to_be_visible()
        docs = view.locator(".api-docs")
        expect(docs.get_by_text("倉庫在庫 · 2.0.0 · OpenAPI 3.1.0", exact=True)).to_be_visible()
        sku = docs.locator(".doc-operation").filter(has_text="GET /items/{sku}")
        toggle = sku.locator(":scope > summary")
        toggle.press("Enter")
        expect(sku.get_by_text("sku（path / string / 必須）", exact=True)).to_be_visible()
        expect(
            sku.get_by_text("SKU-CURRENT", exact=True), "[catalog-current-sku-example]"
        ).to_be_visible()
        expect(sku.get_by_text("TS-01", exact=True)).to_have_count(0)
        schema = sku.get_by_text("application/json のスキーマ", exact=True).first
        schema.press("Enter")
        fields = json.loads(schema.locator("..").locator("pre").inner_text())
        assert {key: entry["type"] for key, entry in fields["properties"].items()} == {
            "sku": "string",
            "stock": "integer",
        }
        capture(view, f"sku-{source}", "同じ現行版のSKU入力例と応答スキーマ")
        toggle.press("Enter")
        expect(sku).not_to_have_attribute("open", "")
        conditions = view.locator(".usage-conditions")
        open_product_page(view, "利用条件")
        expect(conditions.get_by_text(terms, exact=True)).to_be_visible()
        expect(conditions.get_by_text("旧版の在庫照会条件", exact=True)).to_have_count(0)
        open_product_page(view, "変更履歴")
        expect(conditions).to_have_count(0)
        table = view.get_by_role("region", name="公開版の変更履歴").get_by_role("table")
        expect(table.get_by_role("cell", name="1.0.0", exact=True)).to_be_visible()
        expect(table.get_by_role("cell", name="2.0.0", exact=True)).to_be_visible()
        open_product_page(view, "利用条件")
        expect(table).to_have_count(0)
        expect(conditions.get_by_text(terms, exact=True)).to_be_visible()
        open_product_page(view, "API操作")
        toggle.press("Enter")
        expect(sku.get_by_text("SKU-CURRENT", exact=True)).to_be_visible()
        assert view.evaluate("document.documentElement.scrollWidth === innerWidth && scrollX === 0")

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    observe_read_only(page)
    navigate(page, "APIカタログ")
    query = page.get_by_label("キーワードで検索")
    query.fill("棚卸しと引当")
    query.press("Enter")
    result = page.get_by_role("table", name="API一覧").get_by_role(
        "link", name=asset["name"], exact=True
    )
    expect(result).to_be_visible()
    href = result.get_attribute("href")
    assert href == "#/api/" + asset["id"]
    result.press("Enter")
    base = str(api.base_url).rstrip("/")
    expect(page).to_have_url(f"{base}/{href}")
    observe(page, "catalog")
    expect(page).to_have_url(f"{base}/{href}")

    browser = page.context.browser
    assert browser is not None
    direct = browser.new_page(viewport={"width": width, "height": 844})
    try:
        observe_read_only(direct)
        direct.goto(f"{base}/{href}")
        direct.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
        direct.get_by_label("表示モード").select_option(mode)
        expect(direct.locator("html")).to_have_attribute("data-mode", mode)
        expect(direct.get_by_role("navigation", name="検索結果", exact=True)).to_have_count(0)
        observe(direct, "direct")
        expect(direct).to_have_url(f"{base}/{href}")
    finally:
        direct.close()
    assert not writes
