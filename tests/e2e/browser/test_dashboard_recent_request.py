"""利用状況の直近の本人呼び出しから、同じIDの詳細と問い合わせを開く。"""

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers, invocation_headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("幅390pxの明色で本人ログの詳細を開く。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("幅390pxの暗色で本人ログの詳細を開く。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で本人ログの詳細を開く。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅の暗色で本人ログの詳細を開く。"),
        ),
    ),
)
def test_dashboard_recent_opens_same_request(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """メトリクスだけ失敗しても、直近の本人呼び出しから選んだIDで問い合わせを開ける。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    _, _, invoke = approved(api, owner, user)
    call = invocation_headers(api, user)
    ids = [api.get(invoke, headers=call).raise_for_status().headers["x-request-id"] for _ in range(2)]
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    page.route(
        "**/api/metrics?minutes=60",
        lambda route: route.fulfill(status=503, json={"detail": "合成の一時障害"}),
        times=1,
    )
    navigate(page, "利用状況")
    expect(page.get_by_text("メトリクスを取得できませんでした。", exact=True)).to_be_visible()
    expect(
        page.locator(".stat")
        .filter(has=page.get_by_text("直近24時間の呼び出し", exact=True))
        .locator("strong")
    ).to_have_text("2")
    recent = page.locator(".recent-call")
    expect(recent).to_have_count(2)
    for key in ids:
        match = recent.get_by_role("link", name=re.compile(key))
        expect(match, "[dashboard-recent-keep-request]").to_have_attribute("href", "#/logs/" + key)
    capture(page, "dashboard-recent-request", "メトリクスが停止しても直近の本人呼び出しを選べる状態")
    link = recent.get_by_role("link", name=re.compile(ids[0]))
    link.scroll_into_view_if_needed()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    link.press("Enter")
    detail = page.get_by_role("table", name="呼び出しの詳細")
    expect(detail, "[dashboard-recent-keep-request]").to_contain_text(ids[0])
    expect(detail).not_to_contain_text(ids[1])
    expect(detail).to_contain_text("成功（HTTP 200）")
    page.get_by_role("button", name="このIDで問い合わせる", exact=True).click()
    expect(page.get_by_role("heading", name="この呼び出しについて問い合わせる")).to_be_visible()
    expect(page.locator("p.mono").filter(has_text=ids[0])).to_be_visible()
    expect(page.locator("p.mono").filter(has_text=ids[1])).to_have_count(0)
    expect(page.get_by_label("問い合わせ内容")).to_be_visible()
    capture(page, "dashboard-recent-inquiry", "選んだ本人リクエストIDを引き継いだ問い合わせ入力")
