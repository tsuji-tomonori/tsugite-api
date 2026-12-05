"""監査担当の照合作業を画面幅別に実操作で確認する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers, invocation_headers
from tests.support.screenshots import capture_screen

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    "width",
    [
        pytest.param(1440, id="desktop", marks=pytest.mark.case_detail("PC幅で照合する")),
        pytest.param(390, id="mobile", marks=pytest.mark.case_detail("スマートフォン幅で照合する")),
    ],
)
def test_five_action_trace(
    portal_session: PortalSession, width: int, request: pytest.FixtureRequest
) -> None:
    """ホームから5操作で指定した呼び出しの200応答と開始・終了だけを確認できる。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    _, _, path = approved(api, owner, user)
    credentials = invocation_headers(api, user)
    target, other = [
        api.get(path, headers=credentials).raise_for_status().headers["x-request-id"] for _ in range(2)
    ]
    page.set_viewport_size({"width": width, "height": 850})
    open_portal(api, page, "監査担当")
    capture_screen(request.node, page, "auditor", "開始", "履歴照合")
    page.get_by_label("画面・API・マニュアルを検索").fill("監査履歴")
    page.locator("#global-suggestions").get_by_role("link", name="画面 監査履歴", exact=True).click()
    page.get_by_label("照合するリクエストID").fill(target)
    page.get_by_role("button", name="IDで検索").click()
    listing = page.get_by_role("table", name="監査履歴一覧")
    expect(listing).not_to_contain_text(other)
    row = listing.get_by_role("row").filter(has_text=target)
    expect(row).to_contain_text("200")
    capture_screen(request.node, page, "auditor", "判断前", "履歴照合")
    row.get_by_role("button", name="業務操作履歴で照合").press("Enter")
    history = page.get_by_role("table", name="業務操作履歴一覧")
    for operation in ("invoke.start", "invoke.end"):
        expect(history.get_by_role("row").filter(has_text=operation)).to_contain_text(target)
    expect(history).not_to_contain_text(other)
    capture_screen(request.node, page, "auditor", "完了", "履歴照合")
    capture(history, "five-action-trace", "指定したIDの開始・終了を5操作で照合")
