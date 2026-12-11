"""監査担当の照合作業を画面幅別に実操作で確認する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, approved, headers, invocation_headers
from tests.support.catalog_journey import navigate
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


def test_audit_attribution_and_reason(portal_session: PortalSession) -> None:
    """呼び出しの主体・対象と承認理由を、それぞれのリクエストIDで追跡できる。"""
    api, page, capture = portal_session
    owner, user = headers(api, "provider"), headers(api, "consumer")
    product_url, asset = publish(api, owner, FORM)
    application = (
        api.post(
            product_url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "月末の棚卸し"},
        )
        .raise_for_status()
        .json()
    )
    reason = "棚卸しの用途と期間を確認しました"
    approval = (
        api.post(
            "/api/requests/" + application["id"],
            headers=owner,
            json={"action": "approve", "revision": application["revision"], "reason": reason},
        )
        .raise_for_status()
        .headers["x-request-id"]
    )
    path = "/api/invoke/stock-lookup/sandbox/finance/items"
    credentials = invocation_headers(api, user)
    target = api.get(path, headers=credentials).raise_for_status().headers["x-request-id"]
    open_portal(api, page, "監査担当")
    navigate(page, "監査履歴")
    page.get_by_label("照合するリクエストID").fill(target)
    page.get_by_role("button", name="IDで検索").click()
    listing = page.get_by_role("table", name="監査履歴一覧")
    row = listing.get_by_role("row").filter(has_text=target)
    expect(row).to_contain_text("200")
    row.get_by_role("button", name="業務操作履歴で照合").click()
    history = page.get_by_role("table", name="業務操作履歴一覧")
    for operation in ("invoke.start", "invoke.end"):
        entry = history.get_by_role("row").filter(has_text=operation)
        expect(entry).to_contain_text(target)
        expect(entry.get_by_role("cell", name="consumer", exact=True)).to_be_visible()
        expect(entry, "[audit-trace-owner]").to_contain_text("提供元 supply")
        expect(entry).to_contain_text("finance 検証")
        expect(entry).to_contain_text(asset["id"])
    capture(page, "audit-call-attribution", "呼び出しのIDから開始・終了の主体と対象を照合")

    # 判断理由は実行記録のIDと混ぜず、承認時のIDを使って表示する。
    page.locator("summary").filter(has_text="検索条件").click()
    page.get_by_label("リクエストID", exact=True).fill(approval)
    page.get_by_role("button", name="絞り込む", exact=True).click()
    entry = history.get_by_role("row").filter(has_text=approval)
    expect(entry.get_by_text("approve", exact=True)).to_be_visible()
    expect(entry.get_by_role("cell", name="provider", exact=True)).to_be_visible()
    expect(entry).to_contain_text("提供元 supply")
    expect(entry).to_contain_text("finance 検証")
    expect(entry).to_contain_text("対象利用者 consumer")
    expect(entry).to_contain_text(asset["id"])
    expect(entry, "[audit-approval-reason]").to_contain_text(reason)
    expect(history).not_to_contain_text(target)
    capture(page, "approval-audit-reason", "承認時のIDで提供元・主体・対象環境と判断理由を照合")
