"""時間帯別メトリクスの操作領域とキーボードでの調査を確認する。"""

import re
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("幅390pxの明色では、グラフ内を横に動かして調査する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail(
                "幅390pxの暗色では表全体でなくグラフ内だけを横に動かして調査する。"
            ),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("幅1440pxの暗色では、時間帯の幅と焦点を保って調査する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("幅1440pxの明色では時間帯の幅を保ってキーボードで調査する。"),
        ),
    ),
)
def test_metrics_bucket_keyboard_keeps_hit_area(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """各時間帯に幅24px以上を確保し、選んだ非ピーク時間帯のログをキーボードで開く。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    points = [
        {
            "at": f"2026-11-20T{hour:02d}:00:00Z",
            "calls": 1 if hour in (2, 19) else 0,
            "errors": int(hour == 2),
            "denied": 0,
            "max_ms": 450 if hour == 2 else 100 if hour == 19 else 0,
        }
        for hour in range(24)
    ]
    payload = {
        "start": "2026-11-20T00:00:00Z",
        "end": "2026-11-21T00:00:00Z",
        "minutes": 60,
        "points": points,
    }
    page.route(re.compile(r"/api/metrics\?"), lambda route: route.fulfill(json=payload), times=1)
    navigate(page, "メトリクス")
    bars = page.locator(".time-bar")
    expect(bars).to_have_count(24)
    widths = bars.evaluate_all("(buttons) => buttons.map(el => el.getBoundingClientRect().width)")
    assert min(widths) >= 24, "[metric-bucket-hit-width]"
    chart = page.locator(".chart-scroll").filter(has=bars.first)
    chart.focus()
    page.keyboard.press("Tab")
    expect(bars.first).to_be_focused()
    for _ in range(19):
        page.keyboard.press("Tab")
    bucket = bars.nth(19)
    expect(bucket).to_be_focused()
    expect(bucket).to_be_in_viewport(ratio=1)
    assert bucket.evaluate("el => el.matches(':focus-visible')"), "[metric-bucket-keyboard-focus]"
    if width == 390:
        assert chart.evaluate("el => el.scrollLeft > 0 && el.scrollWidth > el.clientWidth")
        assert page.evaluate(
            "window.scrollX === 0 && document.documentElement.scrollWidth <= innerWidth"
        )
    capture(page, "metrics-keyboard-bucket", "キーボードで選んだ、エラー最多枠とは異なる時間帯")
    with page.expect_request(lambda req: "/api/access-logs?" in req.url) as requested:
        page.keyboard.press("Enter")
    params = parse_qs(urlsplit(requested.value.url).query)
    assert params["start"] == ["2026-11-20T19:00:00+00:00"], "[metric-bucket-log-window]"
    assert params["end"] == ["2026-11-20T20:00:00+00:00"], "[metric-bucket-log-window]"
    expect(page.get_by_role("heading", level=1, name="アクセスログ", exact=True)).to_be_visible()
    capture(page, "metrics-keyboard-logs", "選んだ時間帯のUTC範囲で絞り込んだアクセスログ")
