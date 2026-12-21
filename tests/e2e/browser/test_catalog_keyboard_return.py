"""検索候補の終了と、同じカタログ行をキーボードで開き直す動作を照合する。"""

import json
from collections import Counter
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Request, Response, expect

from tests.e2e.browser.test_personal_review_board import tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, source_sha

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("幅390pxの明色で入力と行のフォーカスの復元を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="desktop-dark",
            marks=pytest.mark.case_detail("幅1440pxの暗色で補助検索を含む復元時の通信を確認する。"),
        ),
    ),
)
def test_catalog_keyboard_repeat_keeps_focus(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """候補をEscapeで閉じ、検索・詳細・復帰を再入力せず二巡して通信の重複を照合する。"""
    api, page, _ = portal_session
    provider = headers(api, "provider")
    query, title, other = "Depot", "Depot 倉庫照会", "Depot 倉庫集計"
    asset_path, asset = publish(api, provider, {**FORM, "name": title})
    publish(api, provider, {**FORM, "name": other, "slug": "depot-total"})
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("combobox", name="表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "APIカタログ")
    field = page.get_by_label("画面・API・マニュアルを検索")
    panel = page.locator("#global-suggestions")
    filter_input = page.get_by_label("キーワードで検索")
    table = page.get_by_role("table", name="API一覧")
    selected = table.get_by_role("link", name=title, exact=True)
    expect(selected).to_be_visible()

    traffic: list[tuple[str, str, str]] = []

    def record(sent: Request) -> None:
        url = urlsplit(sent.url)
        if url.path.startswith("/api/"):
            traffic.append((sent.method, url.path, url.query))

    def catalog(res: Response) -> bool:
        url = urlsplit(res.url)
        return (
            res.request.method == "GET"
            and url.path == "/api/catalog-page"
            and parse_qs(url.query).get("q") == [query]
        )

    def read_pair(start: int) -> tuple[int, int]:
        reads = Counter(path for method, path, _ in traffic[start:] if method == "GET")
        return reads["/api/catalog-page"], reads[asset_path]

    page.on("request", record)
    page.evaluate("""() => {
      window.keyboardSearchInputs = [];
      for (const kind of ["input", "change"]) {
        document.addEventListener(kind, event => {
          if (["global-query", "search"].includes(event.target.id)) {
            window.keyboardSearchInputs.push([kind, event.target.id, event.isTrusted, event.target.value]);
          }
        }, true);
      }
    }""")
    proof = f"catalog-keyboard-repeat/{request.node.callspec.id}"

    tab_to(page, field)
    with page.expect_response(catalog) as suggested:
        page.keyboard.type(query)
    assert suggested.value.ok
    candidate = panel.locator(f'a[href="#/api/{asset["id"]}"]')
    expect(candidate).to_be_visible()
    page.keyboard.press("ArrowDown")
    expect(panel.locator("a:focus")).to_have_count(1)
    initial = page.url
    start_escape = len(traffic)
    page.evaluate("window.keyboardSearchInputs.length = 0")
    page.keyboard.press("Escape")
    expect(panel).to_be_hidden()
    expect(field, "[catalog-keyboard-escape-focus]").to_be_focused()
    expect(field).to_have_value(query)
    expect(page).to_have_url(initial)
    assert page.evaluate("window.keyboardSearchInputs") == []
    assert read_pair(start_escape) == (0, 0)
    capture_image(request.node, proof, page, "candidate-closed", "候補を開かず、同じ検索欄に復帰")

    tab_to(page, filter_input)
    page.keyboard.type(query)
    expect(filter_input).to_have_value(query)
    page.evaluate("window.keyboardSearchInputs.length = 0")
    cycles = []
    for _ in range(2):
        start = len(traffic)
        assert filter_input.evaluate("el => el === document.activeElement")
        with page.expect_response(catalog) as filtered:
            page.keyboard.press("Enter")
        assert filtered.value.ok
        assert {item["id"] for item in filtered.value.json()["items"]} >= {asset["id"]}
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        expect(selected).to_be_visible()
        expect(table.get_by_role("link", name=other, exact=True)).to_be_visible()
        origin = page.url
        assert parse_qs(urlsplit(origin.partition("#")[2]).query).get("q") == [query]
        tab_to(page, selected)
        searching = read_pair(start)
        # 最初に入力した値を利用者が確定すると、Chromiumが起こす信頼済みchangeは一度だけ。
        # 明示した初回確定と詳細からの復元による再入力を区別する。
        if not cycles:
            assert page.evaluate("window.keyboardSearchInputs") == [["change", "search", True, query]]
            page.evaluate("window.keyboardSearchInputs.length = 0")
        else:
            assert page.evaluate("window.keyboardSearchInputs") == []

        start = len(traffic)
        with (
            page.expect_response(lambda res: urlsplit(res.url).path == asset_path) as detail,
            page.expect_response(catalog) as auxiliary,
        ):
            page.keyboard.press("Enter")
        assert detail.value.ok and detail.value.json()["id"] == asset["id"]
        assert auxiliary.value.ok
        in_detail = page.get_by_role("heading", name=title, exact=True, level=1)
        expect(in_detail).to_be_visible()
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        compare = page.get_by_role("navigation", name="検索結果", exact=True)
        if width == 1440:
            expect(compare.get_by_role("link", name=other, exact=True)).to_be_visible()
        else:
            expect(compare).to_be_hidden()
        back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
        expect(back).to_have_attribute("href", "#" + origin.partition("#")[2])
        tab_to(page, back)
        opening = read_pair(start)

        start = len(traffic)
        with page.expect_response(catalog) as restored:
            page.keyboard.press("Enter")
        assert restored.value.ok
        expect(page).to_have_url(origin)
        expect(filter_input).to_have_value(query)
        expect(selected, "[catalog-keyboard-return-focus]").to_be_focused()
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        returning = read_pair(start)
        assert page.evaluate("window.keyboardSearchInputs") == [], "[catalog-keyboard-no-reentry]"
        cycles.append((searching, opening, returning))
        # 復帰でフォーカスされた行から、マウスや文字の再入力なしで次の検索位置に進む。
        if len(cycles) == 1:
            tab_to(page, filter_input)

    assert cycles == [((1, 0), (1, 1), (1, 0))] * 2, "[catalog-keyboard-repeat-reads]"
    assert [
        path
        for method, path, _ in traffic
        if method == "GET" and path.startswith("/api/apis/") and path.count("/") == 3
    ] == [asset_path, asset_path]
    assert [path for method, path, _ in traffic if method not in ("GET", "HEAD")] == []
    assert page.evaluate("window.keyboardSearchInputs") == [], "[catalog-keyboard-no-reentry]"
    capture_image(request.node, proof, page, "second-return", "二度目も同じ検索語と対象行へ復帰")
    request.node.user_properties.append(
        (
            "finding",
            json.dumps(
                {
                    "sha": source_sha(),
                    "reads": cycles,
                    "writes": 0,
                    "input_events": 0,
                    "initial_commit_change": 1,
                }
            ),
        )
    )
