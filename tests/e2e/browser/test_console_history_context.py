"""同じ利用者でもブラウザーの保存領域が異なれば実行履歴を共有しないことを確認する。"""

import os
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page, Route, expect, sync_playwright

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.portal_server import serve_portal


@pytest.fixture
def history_tabs(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[PortalSession]:
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'portal.db'}"}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        try:
            context = browser.new_context(timezone_id="Asia/Tokyo")
            page = context.new_page()
            with browser_evidence(request.node, request.node.name, page, page) as capture:
                yield api, page, capture
        finally:
            browser.close()


def test_console_history_stays_in_browser_context(history_tabs: PortalSession) -> None:
    """同一利用者の別タブでは履歴を共有し、独立したブラウザーコンテキストには持ち越さない。"""
    api, origin_tab, capture = history_tabs
    origin = str(api.base_url).rstrip("/")
    endpoint = origin + "/console-history-context-fixture"
    sends: list[str] = []

    def respond(route: Route) -> None:
        sends.append(route.request.method)
        route.fulfill(status=202, body="このブラウザーでだけ実行")

    def open_history(tab: Page) -> None:
        tab.goto(origin + "/#/console-history")
        expect(tab.get_by_role("heading", name="実行履歴", exact=True)).to_be_visible()

    open_portal(api, origin_tab, "利用チーム")
    navigate(origin_tab, "APIクライアント")
    origin_tab.get_by_role("button", name="URL直接入力", exact=True).click()
    origin_tab.route(endpoint, respond)
    origin_tab.locator("#manual-method").select_option("GET")
    origin_tab.locator("#manual-url").fill(endpoint)
    origin_tab.get_by_role("button", name="指定したURLに送信", exact=True).click()
    expect(origin_tab.locator("#manual-response")).to_contain_text("HTTP 202")
    assert sends == ["GET"]

    open_history(origin_tab)
    original = origin_tab.get_by_role("link", name="入力画面に戻す", exact=True)
    expect(original).to_have_count(1)
    href = original.get_attribute("href")
    assert href and href.startswith("#/console?history=")
    entry = "GET " + endpoint
    expect(origin_tab.get_by_text(entry, exact=True)).to_be_visible()
    capture(origin_tab, "history-origin-context", "実行したタブの履歴に対象を表示")

    browser = origin_tab.context.browser
    assert browser is not None
    same_tab = origin_tab.context.new_page()
    isolated_context = browser.new_context()
    try:
        open_history(same_tab)
        expect(same_tab.get_by_text(entry, exact=True), "[history-shared-tab]").to_be_visible()
        linked = same_tab.get_by_role("link", name="入力画面に戻す", exact=True)
        expect(linked).to_have_attribute("href", href)
        capture(same_tab, "history-shared-tab", "同じ保存領域の新しいタブに同じ履歴を表示")

        isolated_tab = isolated_context.new_page()
        open_portal(api, isolated_tab, "利用チーム")
        open_history(isolated_tab)
        expect(
            isolated_tab.get_by_text("実行履歴はありません。", exact=True),
            "[history-isolated-context]",
        ).to_be_visible()
        expect(isolated_tab.get_by_role("link", name="入力画面に戻す", exact=True)).to_have_count(0)
        capture(isolated_tab, "history-isolated-context", "同じ利用者でも独立した保存領域には履歴なし")

        origin_tab.reload()
        expect(origin_tab.get_by_text(entry, exact=True)).to_be_visible()
        expect(original).to_have_attribute("href", href)
        assert sends == ["GET"], "[history-context-no-extra-send]"
        capture(
            origin_tab, "history-origin-retained", "独立した保存領域を開いた後も元のタブの履歴を維持"
        )
    finally:
        isolated_context.close()
        same_tab.close()
