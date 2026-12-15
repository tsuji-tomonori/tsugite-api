"""カタログの実操作で検索語・環境・完全一致タグを使い、先頭ページに戻る。"""

import os
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

from tests.e2e.browser.test_portal import demo_url
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["demo_url"]

QUERY = "北岸サンプル"
MATCH = QUERY + "｜倉庫照会"


def register_products(url: str) -> None:
    """条件を一つずつ外した公開商品と、二ページ目に移動するための商品を用意する。"""
    records = [
        (MATCH, "sandbox", "共同物流"),
        (QUERY + "｜類似タグ", "sandbox", "共同物流管理"),
        (QUERY + "｜環境違い", "production", "共同物流"),
        ("別の地域｜倉庫照会", "sandbox", "共同物流"),
        *((f"ページ送り専用 {i}", "sandbox", "分類外") for i in range(10)),
    ]
    with httpx.Client(base_url=url, trust_env=False, timeout=20) as api:
        owner = headers(api, "provider")
        reviewer = headers(api, "admin")
        for i, (name, environment, tag) in enumerate(records):
            product = {
                **FORM,
                "name": name,
                "slug": f"filter-combination-{i}",
                "targets": {environment: FORM["targets"][environment]},
                "tags": [tag],
            }
            item = api.post("/api/apis", headers=owner, json=product).raise_for_status().json()
            publish_asset(api, "/api/apis/" + item["id"], owner, reviewer).raise_for_status()


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("スマートフォン幅で表示モードを暗くする"),
        ),
        pytest.param(
            1440,
            "light",
            id="desktop-light",
            marks=pytest.mark.case_detail("デスクトップ幅で表示モードを明るくする"),
        ),
    ],
)
def test_catalog_exact_tag_with_keyword_and_environment(
    demo_url: str, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """二ページ目で入力した条件を保ち、検索時も表示件数の変更時も一致する一件を先頭に表示する。"""
    register_products(demo_url)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.goto(demo_url)
            page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
            page.get_by_role("combobox", name="表示モード").select_option(mode)
            navigate(page, "APIカタログ")
            expect(page.get_by_role("heading", name="API一覧（14件）")).to_be_visible()
            page.get_by_role("button", name="次へ", exact=True).press("Enter")
            expect(page.get_by_text("2 / 2 ページ", exact=True)).to_be_visible()
            assert parse_qs(urlsplit(page.url).fragment.partition("?")[2]).get("page") == ["2"]

            keyword = page.get_by_role("textbox", name="キーワードで検索")
            filters = page.locator(".catalog-search .list-disclosure")
            details = filters.locator("summary")
            details.press("Enter")
            environment = page.get_by_label("提供環境", exact=True)
            tag = page.get_by_label("タグ", exact=True)
            tag.select_option("共同物流")
            environment.select_option("sandbox")
            keyword.fill(QUERY)
            capture_image(
                request.node,
                f"catalog-filter-combination/{mode}",
                page,
                "combined-filters",
                "二ページ目で検索語・環境・タグを指定",
            )
            details.press("Enter")
            expect(filters).to_have_js_property("open", False)
            expect(keyword).to_have_value(QUERY)
            expect(tag).to_have_value("共同物流")
            expect(environment).to_have_value("sandbox")

            with page.expect_response(
                lambda response: (
                    urlsplit(response.url).path == "/api/catalog-page"
                    and parse_qs(urlsplit(response.url).query).get("q") == [QUERY]
                )
            ) as filtered:
                keyword.press("Enter")
            params = parse_qs(urlsplit(filtered.value.url).query)
            assert params.get("tag") == ["共同物流"], "[catalog-exact-tag-sent]"
            assert params.get("page") == ["1"] and params.get("environment") == ["sandbox"]
            assert filtered.value.ok
            result = filtered.value.json()
            assert result["page"] == result["total"] == 1
            rows = page.get_by_role("table", name="API一覧").locator("tbody tr")
            expect(rows).to_have_count(1)
            expect(rows.first.get_by_role("link", name=MATCH, exact=True)).to_be_visible()
            expect(details.get_by_text("絞り込み中", exact=True)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            capture_image(
                request.node,
                f"catalog-filter-combination/{mode}",
                page,
                "combined-result",
                "完全一致タグ・環境・検索語で該当する一件のみ表示",
            )
            details.press("Enter")
            clear = filters.get_by_role("button", name="条件をクリア", exact=True)
            assert clear.count() == 1, "[catalog-clear-matches]"
            expect(clear).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            clear.press("Enter")
            expect(page.get_by_role("heading", name="API一覧（14件）")).to_be_visible()
            expect(rows).to_have_count(12)
            expect(page.get_by_text("1 / 2 ページ", exact=True)).to_be_visible()
            expect(keyword).to_have_value("")
            expect(tag).to_have_value("")
            expect(environment).to_have_value("")
            expect(clear).to_have_count(0)
            expect(details.get_by_text("絞り込み中", exact=True)).to_have_count(0)
            assert (
                not {"q", "tag", "environment"}
                & parse_qs(urlsplit(page.url).fragment.partition("?")[2]).keys()
            )
            capture_image(
                request.node,
                f"catalog-filter-combination/{mode}",
                page,
                "combined-clear",
                "一件ある検索結果から全条件を解除し、全商品の先頭ページに復帰",
            )

            page.get_by_role("button", name="次へ", exact=True).press("Enter")
            expect(rows).to_have_count(2)
            details.press("Enter")
            keyword.fill(QUERY)
            tag.select_option("共同物流")
            environment.select_option("sandbox")
            with page.expect_response(
                lambda response: urlsplit(response.url).path == "/api/catalog-page"
            ) as resized:
                page.get_by_label("表示件数", exact=True).select_option("24")
            assert resized.value.ok
            changed = resized.value.json()
            assert (changed["page"], changed["page_size"], changed["total"]) == (
                1,
                24,
                1,
            ), "[catalog-size-current-filters]"
            expect(page.get_by_role("heading", name="API一覧（1件）")).to_be_visible()
            expect(rows).to_have_count(1)
            expect(rows.first.get_by_role("link", name=MATCH, exact=True)).to_be_visible()
            expect(keyword).to_have_value(QUERY)
            expect(tag).to_have_value("共同物流")
            expect(environment).to_have_value("sandbox")
            expect(page.get_by_label("表示件数", exact=True)).to_have_value("24")
            assert parse_qs(urlsplit(page.url).fragment.partition("?")[2]) == {
                "q": [QUERY],
                "tag": ["共同物流"],
                "environment": ["sandbox"],
                "size": ["24"],
            }
            details.press("Enter")
            expect(page.get_by_label("表示件数", exact=True)).to_be_visible()
            capture_image(
                request.node,
                f"catalog-filter-combination/{mode}",
                page,
                "resized-filters",
                "表示件数を変えても入力中の条件を保ち、該当する一件を先頭に表示",
            )
        finally:
            browser.close()
