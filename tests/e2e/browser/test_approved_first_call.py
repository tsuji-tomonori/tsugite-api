"""承認済み商品の初回呼び出しをAPI仕様の画面から行う。"""

import json

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_first_approved_call_reads_response_and_trace(portal_session: PortalSession) -> None:
    """発行済みの認証情報がない利用者も、承認済みの操作で応答と照合IDを確認できる。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, role) for role in ("provider", "consumer"))
    asset, _, invoke = approved(api, owner, consumer)
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    page.get_by_role("link", name="在庫", exact=True).click()
    docs = page.get_by_role("heading", level=2, name="API仕様", exact=True).locator("..")
    expect(docs.get_by_text("初回の実行時に、このAPI専用の個人認証情報を発行します。")).to_be_visible()
    submit = docs.get_by_role("button", name="短期認証で呼び出す", exact=True)
    expect(submit).to_be_enabled()
    capture(page, "first-use-prompt", "承認済みの商品で初回呼び出しの案内を確認")
    with (
        page.expect_response(
            lambda response: (
                response.url.endswith("/api/credentials") and response.request.method == "POST"
            )
        ) as issued,
        page.expect_response(lambda response: response.url.endswith("/token-exchange")) as exchanged,
        page.expect_response(lambda response: response.url.endswith(invoke)) as called,
    ):
        submit.click()
    assert issued.value.ok and exchanged.value.ok
    params = issued.value.request.post_data_json
    assert (params["api_ids"], params["kind"], params["project"]) == ([asset], "personal", "finance")
    result = called.value
    assert result.status == 200 and result.request.method == "GET"
    output = docs.locator('pre[aria-live="polite"]')
    trace = result.headers.get("x-request-id")
    assert trace
    expect(output, "[first-api-call-shows-trace]").to_contain_text(f"リクエストID　{trace}")
    expect(output).to_contain_text("HTTP 200")
    _, _, body = output.inner_text().partition(f"リクエストID　{trace}")
    assert json.loads(body.strip()) == result.json()
    capture(page, "first-use-response", "初回呼び出しのステータス・本文と照合用IDを確認")
