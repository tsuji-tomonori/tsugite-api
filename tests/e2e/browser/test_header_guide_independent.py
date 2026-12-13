"""ヘッダーの使い方ガイドは、商品を取得する通信を待たずに開ける。"""

import os
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Route, expect, sync_playwright

from tests.e2e.browser.test_portal import demo_url
from tests.support.screenshots import capture_image

__all__ = ["demo_url"]

TERM = "夜間バッチ"


def matches(url: str) -> bool:
    """対象の検索語による商品候補の照会だけを見分ける。"""
    target = urlsplit(url)
    return target.path == "/api/catalog-page" and parse_qs(target.query).get("q") == [TERM]


@pytest.mark.parametrize(
    ("width", "theme", "outcome"),
    [
        pytest.param(
            390,
            "dark",
            200,
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色でガイドを先に開ける"),
        ),
        pytest.param(
            1440,
            "light",
            200,
            id="desktop-light",
            marks=pytest.mark.case_detail("通常幅の明色で商品を後から挿入する"),
        ),
        pytest.param(
            1440,
            "dark",
            503,
            id="desktop-unavailable",
            marks=pytest.mark.case_detail("商品取得の失敗を案内してガイドを残す"),
        ),
    ],
)
def test_header_guide_does_not_wait_for_catalog(
    demo_url: str, request: pytest.FixtureRequest, width: int, theme: str, outcome: int
) -> None:
    """商品が遅くてもガイドを選べ、後から結果が届いてもフォーカスを失わない。"""
    held: list[Route] = []

    def delay(route: Route) -> None:
        """同じ語句の合成商品応答だけを保留する。"""
        if matches(route.request.url):
            held.append(route)
        else:
            route.continue_()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.goto(demo_url)
            page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
            page.get_by_role("combobox", name="表示モード").select_option(theme)
            panel = page.locator("#global-suggestions")
            field = page.get_by_label("画面・API・マニュアルを検索")
            page.route("**/api/catalog-page?*", delay)
            with page.expect_request(lambda request: matches(request.url)):
                field.fill(TERM)
            guide = panel.locator('a[href="#/guide/credential"]')
            expect(
                guide, "[header-guide-without-catalog] 商品の通信を待たずにガイドを表示する"
            ).to_be_visible(timeout=3500)
            assert len(held) == 1
            products = panel.locator('a[href^="#/api/"]')
            expect(products).to_have_count(0)
            field.press("ArrowDown")
            expect(guide).to_be_focused()
            proof = f"header-guide-independent/{request.node.callspec.id}"
            capture_image(request.node, proof, page, "guide-before", "商品を待たず選択したガイド")

            with page.expect_response(lambda response: matches(response.url)) as result:
                if outcome == 200:
                    held[0].fulfill(
                        json={"items": [{"id": "synthetic-candidate", "name": "夜間運用API"}]}
                    )
                else:
                    held[0].fulfill(status=503, json={"detail": "検証用の一時障害"})
            assert result.value.status == outcome
            if outcome == 200:
                expect(products).to_have_count(1)
                assert panel.locator("a").first.get_attribute("href") == "#/api/synthetic-candidate"
            else:
                expect(products).to_have_count(0)
                expect(panel.get_by_text("API候補を取得できませんでした。", exact=True)).to_be_visible()
            expect(
                guide, "[header-guide-focus-after-catalog] 選択中のガイドを作り直さない"
            ).to_be_focused()
            capture_image(request.node, proof, page, "guide-after", "応答後もフォーカスを保つ")
            guide.press("Enter")
            expect(page).to_have_url(demo_url.rstrip("/") + "/#/guide/credential")
            expect(page.locator(".guide-article")).to_be_visible()
        finally:
            browser.close()
