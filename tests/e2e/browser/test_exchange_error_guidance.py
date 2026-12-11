"""API仕様の通常操作で、短期認証の失敗理由と再試行結果を確認する。"""

from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_api_docs_shows_exchange_error_description(portal_session: PortalSession) -> None:
    """交換の応答理由を表示し、失敗時は呼び出さず、正常な応答に戻ると実行できる。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, actor) for actor in ("provider", "consumer"))
    _, _, invoke = approved(api, owner, consumer)
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    page.get_by_role("link", name="在庫", exact=True).click()
    docs = page.get_by_role("heading", level=2, name="API仕様", exact=True).locator("..")
    output = docs.locator('pre[aria-live="polite"]')
    calls = []
    issued = []
    page.on(
        "request", lambda request: calls.append(request.url) if request.url.endswith(invoke) else None
    )
    responses = [
        ("unsupported_grant_type", "指定した交換方式を確認してください", "exchange-mode-warning"),
        ("invalid_request", "トークンの種別を確認してください", "exchange-token-warning"),
    ]

    def deny_exchange(route: Route) -> None:
        error, description, _ = responses[len(issued)]
        issued.append(error)
        route.fulfill(status=400, json={"error": error, "error_description": description})

    pattern = "**/api/credentials/*/token-exchange"
    page.route(pattern, deny_exchange, times=len(responses))
    submit = docs.get_by_role("button", name="短期認証で呼び出す", exact=True)
    for _, description, image in responses:
        submit.click()
        expect(output).to_contain_text("HTTP 400")
        expect(output, "[api-docs-shows-exchange-description]").to_contain_text(description)
        expect(submit).to_be_enabled()
        assert calls == []
        capture(page, image, "短期認証の交換に失敗したときの見直し方")

    assert issued == ["unsupported_grant_type", "invalid_request"]
    with page.expect_response(lambda result: result.url.endswith(invoke)) as response:
        submit.click()
    assert response.value.status == 200 and len(calls) == 1
    expect(output).to_contain_text("HTTP 200")
    capture(page, "exchange-retry-success", "交換が正常に戻った後の短期認証とAPIの応答")
