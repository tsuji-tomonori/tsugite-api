"""横断検索で応答順が逆になっても最新の候補を維持する。"""

import os
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Route, expect, sync_playwright

from tests.e2e.browser.test_portal import demo_url
from tests.support.screenshots import capture_image

__all__ = ["demo_url"]

FIRST = "アクセスログ"
NEXT = "API"


def search_term(url: str) -> str:
    """カタログ要求だけから検索語を読む。"""
    target = urlsplit(url)
    if target.path != "/api/catalog-page":
        return ""
    return parse_qs(target.query).get("q", [""])[0]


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
def test_header_keeps_latest_suggestions(
    demo_url: str, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """旧応答より先に画面を出し、新しい商品・手順各4件と操作を旧応答の後も保つ。"""
    delayed: list[Route] = []
    received: list[str] = []

    def reply(route: Route) -> None:
        """合成カタログの最初の応答だけを保留し、返す順を制御する。"""
        term = search_term(route.request.url)
        if term == FIRST:
            delayed.append(route)
        elif term == NEXT:
            received.append(term)
            route.fulfill(
                json={"items": [{"id": f"fresh-{i}", "name": f"新しい候補 {i}"} for i in range(6)]}
            )
        else:
            route.continue_()

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.goto(demo_url)
            page.get_by_role("button", name="利用チーム", exact=True).click(timeout=30000)
            page.get_by_role("combobox", name="表示モード").select_option(mode)
            panel = page.locator("#global-suggestions")
            field = page.get_by_label("画面・API・マニュアルを検索")
            compact = page.locator(".global-search .compact-prompt")
            if width == 390:
                expect(compact, "[header-compact-prompt]").to_be_visible()
                expect(compact).to_have_text("検索")
            else:
                expect(compact).to_be_hidden()
                expect(field).to_have_attribute("placeholder", "商品・ガイドを検索")
            page.route("**/api/catalog-page?*", reply)
            with page.expect_request(lambda request: search_term(request.url) == FIRST):
                field.fill(FIRST)
            expect(compact).to_be_hidden()
            shortcut = panel.get_by_role("link", name="画面 アクセスログ", exact=True)
            expect(shortcut).to_be_visible()
            assert len(delayed) == 1 and not received
            expect(panel.locator('a[href^="#/api/"]')).to_have_count(0)
            capture_image(
                request.node,
                f"header-search-order/{mode}",
                page,
                "header-local",
                "商品を待たずに画面を提示",
            )

            field.fill(NEXT)
            expect(panel.locator('a[href^="#/api/"]')).to_have_count(4)
            expect(panel.locator('a[href^="#/guide/"]')).to_have_count(4)
            assert received == [NEXT]
            assert panel.locator("small").all_text_contents() == sorted(
                panel.locator("small").all_text_contents(), key=("画面", "API", "マニュアル").index
            )
            visible_links = panel.locator("a")
            link_values = "links => links.map(link => [link.getAttribute('href'), link.innerText])"
            before = visible_links.evaluate_all(link_values)
            with page.expect_response(lambda response: search_term(response.url) == FIRST) as old:
                delayed[0].fulfill(json={"items": [{"id": "stale", "name": "古い候補"}]})
            old.value.finished()
            # 応答の処理と描画が終わるのを待つ。送信のタイミングに固定の待ち時間を使わない。
            page.evaluate(
                "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)))"
            )
            assert visible_links.evaluate_all(link_values) == before, "[header-old-result-ignored]"
            expect(field).to_have_value(NEXT)
            field.press("ArrowDown")
            expect(visible_links.first).to_be_focused()
            capture_image(
                request.node,
                f"header-search-order/{mode}",
                page,
                "header-new",
                "遅い応答の後も新しい候補を保持",
            )
            visible_links.first.press("ArrowUp")
            expect(field).to_be_focused()
            field.press("Escape")
            expect(panel).to_be_hidden()
            expect(field).to_be_focused()
        finally:
            browser.close()
