"""同じ合成申請を利用者の申請、提供者の承認、利用者のAPI実行で照合する。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import choose_view, open_product_page
from tests.support.screenshots import capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES
from tests.support.video import detail as video_detail

__all__ = ["portal_session"]


VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で同じ利用申請を追跡する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で同じ利用申請を追跡する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で同じ利用申請を追跡する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で同じ利用申請を追跡する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で同じ利用申請を追跡する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で同じ利用申請を追跡する。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_manual_request_links_submission_review_and_invocation(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """手動審査の同じ申請ID・世代・環境を追い、承認した範囲だけを実行できることを確かめる。"""
    api, page, capture = portal_session
    provider, user = (headers(api, role) for role in ("provider", "consumer"))
    title = "倉庫在庫照会"
    resource, asset = publish(
        api, provider, {**FORM, "name": title, "offers": {"sandbox": {"route": "provider"}}}
    )
    matching = "棚卸し 在庫差異"
    unrelated = "配送追跡"
    for slug, name in (("stock-diff", matching), ("shipping-trace", unrelated)):
        spec = {
            "openapi": "3.0.3",
            "info": {"title": name, "version": "1.0"},
            "paths": {"/shipments": {"get": {"responses": {"200": {"description": name}}}}},
        }
        publish(api, provider, {**FORM, "slug": slug, "name": name, "summary": name, "spec": spec})

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_role("combobox", name="表示モード").select_option(theme)
    catalog = page.locator(".home-groups").get_by_role("link", name="APIカタログ", exact=True)
    video_detail("catalog-start", catalog)
    catalog.press("Enter")
    table = page.get_by_role("table", name="API一覧")
    item_link = table.get_by_role("link", name=title, exact=True)
    query = page.get_by_label("キーワードで検索")
    expect(table.get_by_role("link", name=unrelated, exact=True)).to_be_visible()
    expect(query).to_have_value("")
    capture_scene(request.node, page, 438, 0, "consumer", query)
    query.fill("在庫")
    with page.expect_response(
        lambda res: (
            urlsplit(res.url).path == "/api/catalog-page"
            and parse_qs(urlsplit(res.url).query).get("q") == ["在庫"]
        )
    ) as filtered:
        query.press("Enter")
    assert filtered.value.ok
    assert {item["name"] for item in filtered.value.json()["items"]} == {title, matching}
    expect(table.get_by_role("link", name=unrelated, exact=True)).to_have_count(0)
    expect(table.get_by_role("link", name=matching, exact=True)).to_be_visible()
    capture_scene(request.node, page, 438, 5.5, "consumer", item_link)
    item_link.press("Enter")
    expect(page.get_by_role("heading", name=title, level=1, exact=True)).to_be_visible()
    spec = page.locator(".doc-operation").filter(has_text="GET /items")
    expect(spec).to_be_visible()
    if not spec.evaluate("el => el.open"):
        spec.locator("summary").first.press("Enter")
    expect(spec.get_by_role("button", name="認証して実行")).to_have_count(0)
    video_detail("check-operation", spec.get_by_role("heading", name="レスポンス"))
    open_product_page(page, "利用条件")
    policy = page.get_by_text("承認フロー　提供者が承認", exact=True)
    expect(policy).to_be_visible()
    video_detail("check-terms", policy)
    apply_link = page.get_by_role("link", name="利用申請へ進む", exact=True)
    video_detail("apply-3", apply_link)
    apply_link.press("Enter")
    reason = page.get_by_label("利用目的")
    target = page.locator("#grant-kind")
    summary = page.get_by_role("complementary", name="申請内容の確認")
    page.locator("#project").select_option("finance")
    page.locator("#environment").select_option("sandbox")
    choose_view(page, "grant-kind", "personal")
    for field, expected in (
        ("product", title),
        ("project", "finance"),
        ("target", "自分だけ"),
        ("approval", "提供者が承認"),
    ):
        expect(summary.locator(f"#application-summary-{field}")).to_have_text(expected)
    expect(reason).to_have_value("")
    capture_scene(
        request.node,
        page,
        438,
        10,
        "consumer",
        target if target.is_visible() else page.locator("#grant-kind-tab-personal"),
    )
    choose_view(page, "grant-kind", "project")
    expect(summary.locator("#application-summary-target")).to_have_text("プロジェクト全員")
    video_detail("apply-team", summary)
    reason.focus()
    expect(reason).to_be_focused()
    capture_scene(request.node, page, 438, 15.5, "consumer", reason)
    reason.fill("架空の倉庫を棚卸し")

    base = str(api.base_url).rstrip("/")
    submit = page.get_by_role("button", name="申請する", exact=True)
    video_detail("submit-request", submit)
    with page.expect_response(
        lambda res: res.url == base + resource + "/requests" and res.request.method == "POST"
    ) as submitted:
        submit.press("Enter")
    assert submitted.value.status == 201
    pending = submitted.value.json()
    scope = (asset["id"], "finance", "sandbox")
    assert (pending["asset_id"], pending["project"], pending["environment"]) == scope
    assert pending["status"] == "pending"
    assert submitted.value.request.post_data_json["personal"] is False
    listing = page.get_by_role("table", name="自分の申請", exact=True)
    row = listing.get_by_role("row").filter(has_text="架空の倉庫を棚卸し")
    status = row.get_by_text("承認待ち", exact=True)
    expect(status).to_be_visible()
    expect(row.locator(f'[id="reason-{pending["id"]}"]')).to_have_count(1)
    expect(row.get_by_text("1/1段階　提供プロジェクトのメンバー", exact=True)).to_be_visible()
    capture_scene(request.node, page, 438, 22, "consumer", status)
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
        open_portal(api, reviewer, "提供チーム")
        tasks = reviewer.get_by_role("link", name="要対応のタスク")
        video_detail("review-start", tasks)
        tasks.press("Enter")
        board = reviewer.get_by_role("region", name="要対応", exact=True)
        card = board.get_by_role("button", name="利用承認依頼", exact=False).filter(has_text=title)
        video_detail("review-stock", card)
        card.click()
        detail = reviewer.get_by_role("region", name="タスク詳細")
        purpose = detail.get_by_role("region", name="利用目的と承認範囲")
        expect(purpose).to_contain_text("架空の倉庫を棚卸し")
        video_detail("stock-scope", purpose)
        video_detail("stock-reason", detail.get_by_label("判断理由"))
        detail.get_by_label("判断理由").fill("利用目的を確認した")
        approve = detail.get_by_role("button", name="この段階を承認", exact=True)
        video_detail("approve-stock", approve)
        decision_url = base + "/api/requests/" + pending["id"]
        with reviewer.expect_response(
            lambda res: res.url == decision_url and res.request.method == "POST"
        ) as approved:
            reviewer.once("dialog", lambda dialog: dialog.accept())
            approve.click()
        assert approved.value.status == 200
        assert approved.value.request.post_data_json["revision"] == pending["revision"]
        decision = approved.value.json()
        assert decision["id"] == pending["id"]
        assert decision["revision"] == pending["revision"] + 1
        assert (decision["asset_id"], decision["project"], decision["environment"]) == scope
        assert decision["status"] == "approved"
        expect(detail.get_by_role("button", name="この段階を承認")).to_have_count(0)
        video_detail("reviewed-stock", detail.get_by_role("region", name="最終承認の結果"))
        capture(reviewer, "linked-approval", "提供者が同じ検証環境の申請を承認した画面")
    finally:
        reviewer.close()

    page.reload()
    expect(listing).to_be_visible(timeout=30_000)
    expect(row.get_by_text("利用中", exact=True)).to_be_visible()
    open_api = row.get_by_role("button", name="APIを開く")
    video_detail("invoke-1", open_api)
    open_api.press("Enter")
    expect(page.get_by_role("heading", name=title, exact=True, level=1)).to_be_visible()
    operation = page.locator(".doc-operation").filter(has_text="GET /items")
    if not operation.evaluate("el => el.open"):
        operation.locator("summary").first.press("Enter")
    video_detail("invoke-2", operation.locator("summary").first)
    execute = operation.get_by_role("button", name="認証して実行", exact=True)
    video_detail("run-stock", execute)
    with page.expect_response(lambda res: res.url == base + path and res.request.method == "GET") as ran:
        execute.press("Enter")
    trace = ran.value.headers["x-request-id"]
    assert ran.value.status == 200 and trace and trace != pending["id"]
    expect(operation.locator("pre[aria-live]")).to_contain_text("HTTP 200")
    expect(operation.locator("pre[aria-live]")).to_contain_text(trace)
    assert api.get(other_path, headers=call).status_code == 403
    video_detail("stock-result", operation.locator("pre[aria-live]"))
    capture(page, "linked-invocation", "同じ商品と検証環境の呼び出し結果を確認")
