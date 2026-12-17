"""URL直接入力で使うAPIキーを選ぶ手順と、入力を見直す案内を確認する。"""

import pytest
from playwright.sync_api import Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で送信前の案内を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で送信前の案内を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で送信前の案内を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅の暗色で送信前の案内を確認する。"),
        ),
    ],
)
def test_manual_key_warns_before_sending(portal_session: PortalSession, width: int, mode: str) -> None:
    """キーは未選択で開き、宛先と重複を直す案内を読み、正しいポータルでだけ送信する。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, role) for role in ("provider", "consumer"))
    asset, _, invoke = approved(api, owner, consumer)
    credential = (
        api.post(
            "/api/credentials",
            headers=consumer,
            json={
                "project": "finance",
                "name": "在庫の画面検証",
                "kind": "personal",
                "mode": "bearer",
                "api_ids": [asset],
            },
        )
        .raise_for_status()
        .json()
    )
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "APIクライアント")
    page.get_by_role("button", name="URL直接入力", exact=True).click()
    key = page.get_by_label("APIキー（任意）", exact=True)
    expect(key).to_have_value("")
    key.select_option(value=credential["id"])

    endpoint = str(api.base_url).rstrip("/") + invoke
    no_destination = "https://fixture.invalid/status"
    unexpected = []
    calls = []

    def prevent_external(route: Route) -> None:
        unexpected.append(route.request.url)
        route.abort()

    page.route(no_destination, prevent_external)
    page.on(
        "request",
        lambda outgoing: (
            calls.append(outgoing.url)
            if outgoing.url == endpoint or outgoing.url.endswith("/token-exchange")
            else None
        ),
    )
    url = page.get_by_label("リクエストURL", exact=True)
    fields = page.get_by_label("ヘッダー（任意）", exact=True)
    send = page.get_by_role("button", name="指定したURLに送信", exact=True)
    output = page.locator("#manual-response")
    url.fill(no_destination)
    send.click()
    expect(output).to_contain_text("このポータルの")
    expect(send).to_be_enabled()
    assert unexpected == calls == []
    capture(page, "manual-key-url-warning", "キーの認証はポータルの呼び出しURLで使う案内")

    url.fill(endpoint)
    fields.fill("Authorization: Bearer test-placeholder")
    send.click()
    expect(output, "[manual-shows-duplicate-header-warning]").to_contain_text(
        "手入力した認証・画面識別ヘッダーを削除してください"
    )
    expect(send).to_be_enabled()
    assert unexpected == calls == []
    capture(page, "manual-key-header-warning", "重複する認証の入力を送信前に見直す案内")

    fields.fill("")
    with page.expect_response(endpoint) as response:
        send.click()
    assert response.value.status == 200 and unexpected == []
    expect(output).to_contain_text("HTTP 200")
    assert len(calls) == 2 and calls[0].endswith("/token-exchange") and calls[1] == endpoint
    capture(page, "manual-key-corrected-response", "認証の入力を直してポータル内の応答を確認")
