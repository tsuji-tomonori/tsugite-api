"""委任付きの利用申請から実行と監査まで、合成データを同じ業務単位で照合する。"""

from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Page, Response, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]

LEADER_EMAIL = "route-lead@example.org"
PURPOSE = "合成の棚卸し情報を確認"
DELEGATE_REASON = "担当部署で対象を確認しました"
FINAL_REASON = "提供担当者が操作と利用条件を確認しました"


def prepare_request_scope(api: httpx.Client) -> dict[str, Any]:
    """公開済み商品と審査を委任された合成部署を準備し、利用申請は作成しない。"""
    admin, owner = (headers(api, role) for role in ("admin", "provider"))
    api.put(
        "/api/workspace/units/review", headers=admin, json={"name": "審査部", "kind": "department"}
    ).raise_for_status()
    lead = (
        api.post(
            "/api/members",
            headers=admin,
            json={
                "full_name": "試験 花子",
                "email": LEADER_EMAIL,
                "role": "consumer",
                "project": "finance",
            },
        )
        .raise_for_status()
        .json()
    )
    for subject, leader in (("consumer", False), (lead["subject"], True)):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": "review", "leader": leader},
        ).raise_for_status()
    _, asset = publish(
        api,
        owner,
        {**FORM, "offers": {"sandbox": {"route": "custom", "steps": ["unit/review", "provider"]}}},
    )
    return asset


def set_theme(page: Page, mode: str) -> None:
    """実際に選んだ表示モードが適用されるまで待つ。"""
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)


def approve_inbox(page: Page, endpoint: str, revision: int) -> Response:
    """既存の確認を経た承認が同じ申請の現在版に一度だけ送られることを確認する。"""
    with page.expect_response(
        lambda response: response.request.method == "POST" and response.url.endswith(endpoint)
    ) as decision:
        page.once("dialog", lambda dialog: dialog.accept())
        page.get_by_role("button", name="承認", exact=True).press("Enter")
    response = decision.value
    assert response.ok
    assert response.request.post_data_json["revision"] == revision
    expect(page.get_by_text("申請状態を更新しました")).to_be_visible()
    return response


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で申請から監査まで通す。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で申請から監査まで通す。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で申請から監査まで通す。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅の暗色で申請から監査まで通す。"),
        ),
    ],
)
def test_ordered_usage_journey(portal_session: PortalSession, width: int, mode: str) -> None:
    """利用者の申請・委任審査・最終承認と実行時の監査を同一申請、別の実行IDで照合する。"""
    api, auditor, capture = portal_session
    asset = prepare_request_scope(api)
    browser = auditor.context.browser
    assert browser is not None
    viewport = {"width": width, "height": 900}
    consumer, delegate, provider = (browser.new_page(viewport=viewport) for _ in range(3))
    auditor.set_viewport_size(viewport)
    try:
        open_portal(api, consumer, "利用チーム")
        set_theme(consumer, mode)
        navigate(consumer, "APIカタログ")
        consumer.get_by_role("link", name="在庫", exact=True).press("Enter")
        consumer.get_by_role("link", name="利用申請へ進む", exact=True).press("Enter")
        consumer.locator("#project").select_option("finance")
        consumer.locator("#environment").select_option("sandbox")
        consumer.get_by_label("利用目的").fill(PURPOSE)
        request_route = "/api/apis/" + asset["id"] + "/requests"
        with consumer.expect_response(
            lambda response: response.request.method == "POST" and response.url.endswith(request_route)
        ) as submitted:
            consumer.get_by_role("button", name="申請する", exact=True).press("Enter")
        assert submitted.value.status == 201
        application = submitted.value.json()
        application_id = application["id"]
        assert application["status"] == "pending" and application["stage"] == "unit/review"
        assert application["asset_id"] == asset["id"]
        endpoint = "/api/requests/" + application_id
        own = (
            consumer.get_by_role("table", name="自分の申請", exact=True)
            .get_by_role("row")
            .filter(has=consumer.locator(f'[id="reason-{application_id}"]'))
        )
        expect(own.get_by_text("承認待ち", exact=True)).to_be_visible()
        capture(consumer, "ordered-application-submitted", "同じ利用申請の承認待ちを利用者が確認")

        delegate.goto(str(api.base_url))
        delegate.get_by_text("追加したユーザーでログイン").click()
        delegate.get_by_label("登録メールアドレス").fill(LEADER_EMAIL)
        delegate.get_by_role("button", name="このユーザーでログイン").press("Enter")
        expect(delegate.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        set_theme(delegate, mode)
        navigate(delegate, "届いた申請")
        delegate.get_by_label("承認・却下理由").fill(DELEGATE_REASON)
        delegated = approve_inbox(delegate, endpoint, application["revision"]).json()
        assert delegated["id"] == application_id and delegated["status"] == "pending"
        assert delegated["stage"] == "provider"
        capture(delegate, "ordered-delegate-approved", "委任先の承認後も、同じ申請は提供者の承認待ち")

        open_portal(api, provider, "提供チーム")
        set_theme(provider, mode)
        navigate(provider, "届いた申請")
        reason = provider.get_by_label("承認・却下理由")
        reason.fill(FINAL_REASON)
        attempts: list[int] = []
        provider.on(
            "request",
            lambda request: (
                attempts.append(request.post_data_json["revision"])
                if request.method == "POST" and request.url.endswith(endpoint)
                else None
            ),
        )
        with provider.expect_event("dialog") as cancelled:
            provider.once("dialog", lambda dialog: dialog.dismiss())
            provider.get_by_role("button", name="承認", exact=True).press("Enter")
        assert "在庫" in cancelled.value.message and FINAL_REASON in cancelled.value.message
        expect(reason).to_have_value(FINAL_REASON)
        assert not attempts
        own_headers = headers(api, "consumer")
        snapshot = api.get("/api/requests", headers=own_headers).raise_for_status().json()
        assert [(r["status"], r["revision"]) for r in snapshot if r["id"] == application_id] == [
            ("pending", delegated["revision"])
        ]
        capture(provider, "ordered-approval-cancelled", "取消では同じ申請の利用権を付与しない")
        decision = approve_inbox(provider, endpoint, delegated["revision"])
        result = decision.json()
        assert result["id"] == application_id and result["status"] == "approved"
        assert attempts == [delegated["revision"]]
        approval_id = decision.headers["x-request-id"]
        capture(provider, "ordered-provider-approved", "提供者の最終判断で、同じ申請の利用を承認")

        with consumer.expect_response(
            lambda response: (
                response.request.method == "GET" and urlsplit(response.url).path == "/api/requests"
            )
        ) as reread:
            consumer.reload()
        fresh = [row for row in reread.value.json() if row["id"] == application_id]
        assert [row["status"] for row in fresh] == ["approved"]
        active = (
            consumer.get_by_role("table", name="自分の申請", exact=True)
            .get_by_role("row")
            .filter(has=consumer.get_by_text("利用目的　" + PURPOSE, exact=True))
            .filter(has=consumer.get_by_role("rowheader", name="在庫", exact=True))
        )
        expect(active).to_have_count(1)
        expect(active.get_by_role("cell").nth(1)).to_contain_text("利用中")
        expect(active).to_contain_text(FINAL_REASON)
        active.get_by_role("button", name="APIを開く", exact=True).press("Enter")
        expect(consumer.get_by_role("heading", name="API仕様")).to_be_visible()
        operation = consumer.locator(".doc-operation").filter(
            has=consumer.locator("summary", has_text="GET /items")
        )
        if operation.get_attribute("open") is None:
            operation.locator("summary").first.click()
        with consumer.expect_response(
            lambda response: (
                response.request.method == "GET"
                and response.url.endswith("/invoke/stock-lookup/sandbox/finance/items")
            )
        ) as invoked:
            operation.get_by_role("button", name="短期認証で呼び出す", exact=True).press("Enter")
        assert invoked.value.status == 200
        trace = invoked.value.headers["x-request-id"]
        assert len({trace, approval_id, application_id}) == 3
        expect(operation.locator("pre[aria-live]").filter(has_text="HTTP 200")).to_contain_text(trace)
        capture(consumer, "ordered-usage-invoked", "承認した対象操作の実HTTP 200を利用者が確認")

        open_portal(api, auditor, "監査担当")
        set_theme(auditor, mode)
        navigate(auditor, "監査履歴")
        auditor.get_by_label("照合するリクエストID").fill(trace)
        auditor.get_by_role("button", name="IDで検索", exact=True).press("Enter")
        listing = auditor.get_by_role("table", name="監査履歴一覧")
        target = listing.get_by_role("row").filter(has_text=trace)
        expect(target).to_contain_text("200")
        target.get_by_role("link", name=trace, exact=True).press("Enter")
        detail = auditor.get_by_role("table", name="呼び出しの詳細")
        expect(
            detail.get_by_role("row")
            .filter(has_text="実行時の公開版")
            .get_by_role("cell", name="1", exact=True)
        ).to_be_visible()
        expect(detail).to_contain_text("人による承認")
        expect(auditor.get_by_text(approval_id, exact=True)).to_be_visible()
        capture(auditor, "ordered-audit-execution", "実行IDに結びつく公開版と別の最終承認IDを確認")
        auditor.get_by_role("button", name="業務操作履歴で照合", exact=True).press("Enter")
        history = auditor.get_by_role("table", name="業務操作履歴一覧")
        for action in ("invoke.start", "invoke.end"):
            entry = history.get_by_role("row").filter(has_text=action)
            expect(entry).to_have_count(1)
            expect(entry).to_contain_text(trace)
            expect(entry).to_contain_text("consumer")
            expect(entry).to_contain_text(asset["id"])
        expect(history).not_to_contain_text(approval_id)
    finally:
        for page in (consumer, delegate, provider):
            page.close()
