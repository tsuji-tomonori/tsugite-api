"""APIクライアントのURL直接入力で応答を読み、転送先には進まないことを確認する。"""

from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_manual_url_displays_http_response(portal_session: PortalSession) -> None:
    """キーを選ばずにHTTPステータスと本文を読み、別URLへの案内は追従しない。"""
    api, page, capture = portal_session
    open_portal(api, page, "利用チーム")
    navigate(page, "APIクライアント")
    page.get_by_role("button", name="URL直接入力", exact=True).click()
    expect(page.get_by_label("APIキー（任意）", exact=True)).to_have_value("")
    url = page.get_by_label("リクエストURL", exact=True)
    send = page.get_by_role("button", name="指定したURLに送信", exact=True)
    output = page.locator("#manual-response")
    fixture = str(api.base_url).rstrip("/") + "/manual-test"
    visits = []

    def respond(route: Route) -> None:
        visits.append(route.request.url.removeprefix(fixture))
        match visits[-1]:
            case "/status":
                route.fulfill(status=202, body="照会を受け付けました")
            case "/old":
                route.fulfill(status=302, headers={"Location": fixture + "/new"})
            case _:
                route.fulfill(status=200, body="新しい接続先")

    page.route(fixture + "/**", respond)
    url.fill(fixture + "/status")
    with page.expect_request(fixture + "/status") as outgoing:
        send.click()
    expect(output).to_contain_text("HTTP 202")
    expect(output, "[manual-http-displays-body]").to_contain_text("照会を受け付けました")
    assert {"authorization", "cookie"}.isdisjoint(outgoing.value.all_headers())
    capture(page, "manual-http-response", "URL直接入力でHTTP 202と応答の本文を確認")

    url.fill(fixture + "/old")
    send.click()
    expect(output).to_contain_text(
        "応答を取得できませんでした。接続先のURL、CORS設定、リダイレクトの有無を確認してください。"
    )
    assert visits == ["/status", "/old"]
    capture(page, "manual-http-redirect", "案内先へ移らずに送信結果の確認方法を表示")
