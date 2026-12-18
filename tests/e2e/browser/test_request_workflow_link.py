"""同じ合成申請を利用者の申請、提供者の承認、利用者のAPI実行で照合する。"""

from playwright.sync_api import expect

from tests.e2e.browser.test_personal_review_board import open_review_board
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_manual_request_links_submission_review_and_invocation(portal_session: PortalSession) -> None:
    """手動審査の同じ申請ID・世代・環境を追い、承認した範囲だけを実行できることを確かめる。"""
    api, page, capture = portal_session
    provider, user = (headers(api, role) for role in ("provider", "consumer"))
    title = "倉庫在庫照会"
    resource, asset = publish(
        api, provider, {**FORM, "name": title, "offers": {"sandbox": {"route": "provider"}}}
    )
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    page.get_by_role("link", name=title, exact=True).press("Enter")
    page.get_by_role("link", name="利用申請へ進む", exact=True).press("Enter")
    page.get_by_label("利用目的").fill("架空の倉庫を棚卸し")
    page.locator("#project").select_option("finance")
    page.locator("#grant-kind").select_option("project")
    page.locator("#environment").select_option("sandbox")

    base = str(api.base_url).rstrip("/")
    with page.expect_response(
        lambda res: res.url == base + resource + "/requests" and res.request.method == "POST"
    ) as submitted:
        page.get_by_role("button", name="申請する", exact=True).press("Enter")
    assert submitted.value.status == 201
    pending = submitted.value.json()
    scope = (asset["id"], "finance", "sandbox")
    assert (pending["asset_id"], pending["project"], pending["environment"]) == scope
    assert pending["status"] == "pending"
    listing = page.get_by_role("table", name="自分の申請", exact=True)
    row = listing.get_by_role("row").filter(has_text="架空の倉庫を棚卸し")
    expect(row.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(row.get_by_role("button", name="APIを開く")).to_have_count(0)
    path = "/api/invoke/stock-lookup/sandbox/finance/items"
    other_path = "/api/invoke/stock-lookup/production/finance/items"
    call = invocation_headers(api, user)
    assert api.get(path, headers=call).status_code == 403
    capture(page, "linked-submission", "検証環境の手動審査に申請した利用者の画面")

    browser = page.context.browser
    assert browser is not None
    reviewer = browser.new_page(viewport=page.viewport_size)
    try:
        open_review_board(api, reviewer, "提供チーム")
        board = reviewer.get_by_role("region", name="要対応", exact=True)
        board.get_by_role("button", name="利用承認依頼", exact=False).filter(has_text=title).click()
        detail = reviewer.get_by_role("region", name="タスク詳細")
        detail.get_by_label("判断理由").fill("利用目的を確認した")
        decision_url = base + "/api/requests/" + pending["id"]
        with reviewer.expect_response(
            lambda res: res.url == decision_url and res.request.method == "POST"
        ) as approved:
            reviewer.once("dialog", lambda dialog: dialog.accept())
            detail.get_by_role("button", name="この段階を承認", exact=True).click()
        assert approved.value.status == 200
        assert approved.value.request.post_data_json["revision"] == pending["revision"]
        decision = approved.value.json()
        assert decision["id"] == pending["id"]
        assert decision["revision"] == pending["revision"] + 1
        assert (decision["asset_id"], decision["project"], decision["environment"]) == scope
        assert decision["status"] == "approved"
        expect(detail.get_by_role("button", name="この段階を承認")).to_have_count(0)
        capture(reviewer, "linked-approval", "提供者が同じ検証環境の申請を承認した画面")
    finally:
        reviewer.close()

    page.reload()
    expect(row.get_by_text("利用中", exact=True)).to_be_visible()
    row.get_by_role("button", name="APIを開く").press("Enter")
    expect(page.get_by_role("heading", name=title, exact=True, level=1)).to_be_visible()
    operation = page.locator(".doc-operation").filter(has_text="GET /items")
    if not operation.evaluate("el => el.open"):
        operation.locator("summary").first.press("Enter")
    with page.expect_response(lambda res: res.url == base + path and res.request.method == "GET") as ran:
        operation.get_by_role("button", name="認証して実行", exact=True).press("Enter")
    trace = ran.value.headers["x-request-id"]
    assert ran.value.status == 200 and trace and trace != pending["id"]
    expect(operation.locator("pre[aria-live]")).to_contain_text("HTTP 200")
    expect(operation.locator("pre[aria-live]")).to_contain_text(trace)
    assert api.get(other_path, headers=call).status_code == 403
    capture(page, "linked-invocation", "同じ商品と検証環境の呼び出し結果を確認")
