"""本人の現在ページにある問い合わせを一覧の文脈を保ったまま確認する。"""

import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Request, Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390, "light", id="mobile-light", marks=pytest.mark.case_detail("狭幅で詳細から一覧に戻る")
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("広幅で一覧と詳細を並べる")
        ),
    ],
)
def test_own_inquiry_paired_view(portal_session: PortalSession, width: int, mode: str) -> None:
    """本人の同じ受付の表示と一覧復帰ができ、別ページへの遅い応答を描画しない。"""
    api, page, capture = portal_session
    mine, other = (headers(api, role) for role in ("consumer", "provider"))
    keys = [f"{n:032x}" for n in range(100, 122)]
    alien = f"{999:032x}"
    for receipt in keys:
        api.post(
            "/api/inquiries",
            headers=mine,
            json={"inquiry_id": receipt, "question": "本人の合成相談 " + receipt},
        ).raise_for_status()
    api.post(
        "/api/inquiries", headers=other, json={"inquiry_id": alien, "question": "無関係な合成相談"}
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "問い合わせ")
    writes: list[str] = []

    def track(request: Request) -> None:
        if request.method != "GET" and urlsplit(request.url).path.startswith("/api/inquiries"):
            writes.append(request.method)

    page.on("request", track)
    table = page.get_by_role("table", name="自分の問い合わせ", exact=True)
    detail = page.get_by_role("region", name="問い合わせの詳細", exact=True)
    table_row_buttons = table.get_by_role("button", name=re.compile("一覧内で表示・受付番号 "))
    expect(table_row_buttons).to_have_count(20)
    first_key = str(table_row_buttons.first.get_attribute("id")).removeprefix("own-inquiry-select-")
    assert first_key in keys
    page.get_by_role("button", name="次へ", exact=True).press("Enter")
    expect(table_row_buttons).to_have_count(2)
    key = str(table_row_buttons.first.get_attribute("id")).removeprefix("own-inquiry-select-")
    assert key in keys and key != first_key
    choose = table.get_by_role("button", name="一覧内で表示・受付番号 " + key, exact=True)
    original = page.url
    assert "offset=20" in original
    if width == 390:
        choose.press("Enter")
    else:
        choose.locator("..").locator(".inquiry-question").click()
        expect(page, "[inquiry-row-action]").to_have_url(re.compile("selected=" + key))
    expect(
        detail.get_by_text("受付番号 " + key, exact=True), "[own-inquiry-selected-detail]"
    ).to_be_visible()
    expect(detail.get_by_role("heading", level=2)).to_be_focused()
    expect(detail.get_by_text("回答待ち", exact=True)).to_be_visible()
    expect(detail.get_by_role("link", name="タスク詳細を開く")).to_have_attribute(
        "href", "#/tasks/INQ-" + key
    )
    if width == 390:
        expect(table).to_be_hidden()
    else:
        expect(table).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(page, "own-inquiry-paired-detail", "選んだ本人の受付と回答を表示")
    page.get_by_role("button", name="問い合わせ一覧に戻る", exact=True).press("Enter")
    expect(page).to_have_url(original)
    expect(choose).to_be_focused()
    capture(page, "own-inquiry-paired-return", "同じページと受付の操作に復帰")
    pending: list[Route] = []

    def hold(route: Route) -> None:
        if parse_qs(urlsplit(route.request.url).query).get("offset") == ["20"] and not pending:
            pending.append(route)
        else:
            route.continue_()

    pattern = re.compile(r"/api/inquiries\?")
    page.route(pattern, hold)
    with page.expect_request(lambda r: "/api/inquiries?" in r.url and "offset=20" in r.url):
        choose.press("Enter")
    page.wait_for_function('location.hash.includes("selected=")')
    assert len(pending) == 1
    page.evaluate(
        """id => {
            window.staleInquiryPanels = [];
            const observe = () => {
                if (document.querySelector('.own-inquiry-detail')?.textContent.includes(id))
                    window.staleInquiryPanels.push(true);
            };
            new MutationObserver(observe).observe(document.documentElement, {subtree:true,childList:true});
            history.pushState(null, '', '#/inquiries?scope=mine&offset=0&selected=' + id);
            dispatchEvent(new PopStateEvent('popstate'));
        }""",
        key,
    )
    pending[0].continue_()
    expect(table.get_by_text("本人の合成相談 " + first_key, exact=True)).to_be_visible()
    expect(detail, "[own-inquiry-current-page-only]").to_have_count(0)
    assert page.evaluate("window.staleInquiryPanels") == [], "[own-inquiry-stale-dropped]"
    page.unroute(pattern, hold)
    with page.expect_response(lambda r: "/api/inquiries?" in r.url and "offset=0" in r.url):
        page.evaluate(
            """id => {
                history.pushState(null, '', '#/inquiries?scope=mine&offset=0&selected=' + id);
                dispatchEvent(new PopStateEvent('popstate'));
            }""",
            alien,
        )
    expect(table.get_by_text("本人の合成相談 " + first_key, exact=True)).to_be_visible()
    expect(detail).to_have_count(0)
    expect(page.get_by_text("無関係な合成相談", exact=True)).to_have_count(0)
    assert writes == []
