"""カタログから商品固有の操作と応答スキーマを確認する。"""

import json
import re

import pytest
from playwright.sync_api import expect

from packages.tools.demo.seed_marketplace import CATALOG, offer
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers, publish_asset
from tests.support.catalog_journey import open_guide_action

__all__ = ["portal_session"]


def test_catalog_shows_distinct_sample_business_specs(
    portal_session: PortalSession, request: pytest.FixtureRequest
) -> None:
    """利用者が倉庫在庫と返品査定を探し、それぞれで固有の5操作と明細項目を確認できる。"""
    api, page, capture = portal_session
    owner, admin = (headers(api, role) for role in ("provider", "admin"))
    examples = (
        (
            "warehouse-stock",
            "倉庫在庫",
            ("/items", "/items/{sku}", "/warehouses", "/low-stock", "/stock-total"),
            {"sku": "string", "stock": "integer"},
        ),
        (
            "return-grading",
            "返品査定",
            (
                "/appraisals",
                "/appraisals/{return_id}",
                "/return-grades",
                "/budget-resales",
                "/resale-prices",
            ),
            {"return_id": "string", "grade": "string", "disposition": "string", "resale_yen": "integer"},
        ),
    )
    for slug, _, _, _ in examples:
        source = next(item for item in CATALOG if item["slug"] == slug)
        row = api.post("/api/apis", headers=owner, json=offer(source)).raise_for_status().json()
        publish_asset(api, "/api/apis/" + row["id"], owner, admin).raise_for_status()

    open_portal(api, page, "利用チーム")
    open_guide_action(page, "APIを探して利用を申請する", "APIカタログ")
    for slug, title, paths, field_types in examples:
        search = page.get_by_label("キーワードで検索")
        search.fill(title)
        search.press("Enter")
        row = page.get_by_role("table", name="API一覧").get_by_role("link", name=title, exact=True)
        expect(row).to_have_count(1)
        row.click()
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name="API仕様", exact=True)).to_be_visible()
        summaries = page.locator(".doc-operation > summary")
        expect(summaries, "[sample-distinct-operations]").to_have_count(6)
        for path in (*paths, "/health"):
            named = summaries.filter(has_text=re.compile(r"^GET " + re.escape(path) + r"(?:\s|$)"))
            expect(named, "[sample-distinct-operations]").to_have_count(1)

        detail = summaries.filter(has_text=re.compile(r"^GET " + re.escape(paths[1]) + r"(?:\s|$)"))
        detail.click()
        response = detail.locator("..").get_by_text("application/json のスキーマ", exact=True).first
        response.click()
        code = response.locator("..").locator("pre")
        expect(code).to_be_visible()
        schema = json.loads(code.inner_text())
        assert {name: field["type"] for name, field in schema["properties"].items()} == field_types, (
            "[sample-detail-fields]"
        )
        request.node.user_properties.append(
            (
                "finding",
                f"{title}：業務操作5件（{'、'.join(paths)}）、共通のGET /health、"
                f"明細の応答（{'、'.join(f'{name}: {kind}' for name, kind in field_types.items())}）を照合。",
            )
        )
        code.scroll_into_view_if_needed()
        capture(page, slug + "-detail-schema", title + "の明細操作で返る項目と型")
        page.get_by_role("link", name="APIカタログへ戻る", exact=True).click()
