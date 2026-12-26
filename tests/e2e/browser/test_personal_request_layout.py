"""狭いスマートフォンでも自分の申請の商品名と審査状況を並べて読めることを検証する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(320, "dark", id="320-dark", marks=pytest.mark.case_detail("幅320pxのダーク表示")),
        pytest.param(390, "light", id="390-light", marks=pytest.mark.case_detail("幅390pxのライト表示")),
    ],
)
def test_personal_request_keeps_title_and_status_readable(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """狭幅では申請全体を横移動せずに読み書きでき、広幅では見出しが隣の列と重ならない。"""
    api, page, _ = portal_session
    owner, requester = (headers(api, role) for role in ("provider", "consumer"))
    title = "全国倉庫の在庫状況照会"
    item, _ = publish(
        api,
        owner,
        {**FORM, "name": title, "offers": {"production": {"route": "custom", "steps": ["admin"]}}},
    )
    api.post(
        item + "/requests",
        headers=requester,
        json={"project": "finance", "personal": True, "environment": "production", "reason": "棚卸"},
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("combobox", name="表示モード").select_option(theme)
    navigate(page, "自分の申請")
    region = page.get_by_role("region", name="自分の申請", exact=True)
    row = region.get_by_role("row").filter(has=page.get_by_role("rowheader", name=title, exact=True))
    expect(row.get_by_text("承認待ち", exact=True)).to_be_visible()
    title_width, lines = row.get_by_role("rowheader").evaluate("""cell => {
        const range = document.createRange();
        range.selectNodeContents(cell);
        return [cell.clientWidth, range.getClientRects().length];
    }""")
    assert title_width >= 90 and lines <= 3, "[my-request-title-readable] 商品名が1文字ずつ折り返さない"
    left, right = region.evaluate(
        "el => [el.getBoundingClientRect().left, el.getBoundingClientRect().right]"
    )
    for cell in (
        row.get_by_role("rowheader"),
        row.get_by_role("cell").nth(0),
        row.get_by_role("cell").nth(1),
    ):
        box = cell.bounding_box()
        assert box and box["x"] >= left and box["x"] + box["width"] <= right + 1, (
            "[my-request-status-visible] 初期位置で商品・対象環境・審査状況が読める"
        )
    assert region.evaluate("el => el.scrollWidth <= el.clientWidth"), (
        "[my-request-title-readable] 申請先・状態・利用目的・操作まで横移動なしで読める"
    )
    expect(row.get_by_text("finance · 本番", exact=True)).to_be_visible()
    expect(row.get_by_text("1/1段階　管理者", exact=True)).to_be_visible()
    expect(region.get_by_role("columnheader"), "[my-request-heading-in-cell]").to_have_text(
        ["API", "利用先・環境", "申請状況", "申請内容", "操作"]
    )
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture_image(
        request.node, f"my-request-layout/{width}-{theme}", page, "request-status", "申請と審査状況"
    )
    reason = row.get_by_label("取下げ理由")
    reason.focus()
    expect(reason).to_be_focused()
    reason.press("Tab")
    action = row.get_by_role("button", name="申請を取り下げる", exact=True)
    expect(action).to_be_focused()
    expect(action).to_be_in_viewport()
    assert region.evaluate("el => el.scrollLeft === 0")
    page.set_viewport_size({"width": 1280, "height": 900})
    region.scroll_into_view_if_needed()
    expect(region.get_by_role("columnheader").first).to_be_in_viewport()
    headings = region.locator("table > thead th").evaluate_all("""cells => cells.map(cell => {
        const range = document.createRange();
        range.selectNodeContents(cell);
        const rects = [...range.getClientRects()];
        const bounds = cell.getBoundingClientRect();
        return {
            label: cell.textContent,
            inCell: rects.every(rect => rect.left >= bounds.left && rect.right <= bounds.right),
            tops: rects.map(rect => rect.top),
            bottoms: rects.map(rect => rect.bottom),
        };
    })""")
    for heading in headings:
        assert (
            heading["tops"] and heading["inCell"] and max(heading["tops"]) < min(heading["bottoms"])
        ), f"[my-request-heading-in-cell] {width}px {heading['label']} の見出しが一行で列内に収まる"
