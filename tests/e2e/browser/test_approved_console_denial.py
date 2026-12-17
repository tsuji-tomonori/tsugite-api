"""承認済みAPIクライアントで正常応答の後に受けた拒否を区別する。"""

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
            width,
            mode,
            id=f"{scope}-{mode}",
            marks=pytest.mark.case_detail(f"{size}の{theme}で拒否が直前の成功表示に置き換わる。"),
        )
        for width, scope, size in [(390, "mobile", "狭幅"), (1440, "wide", "広幅")]
        for mode, theme in [("light", "明色"), ("dark", "暗色")]
    ],
)
def test_approved_console_denial_replaces_previous_success(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """同じ選択で再実行し、403を古い成功表示ではなく現在の失敗として読む。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, actor) for actor in ("provider", "consumer"))
    asset, _, invoke = approved(api, owner, consumer)
    api.post(
        "/api/credentials",
        headers=consumer,
        json={
            "project": "finance",
            "name": "照会用の個人キー",
            "kind": "personal",
            "mode": "bearer",
            "api_ids": [asset],
            "operations": {asset: ["GET /items"]},
        },
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "APIクライアント")
    page.get_by_label("API商品", exact=True).select_option(label="在庫")
    expect(page.get_by_label("OpenAPIの操作", exact=True)).to_have_value("GET /items")
    key = page.get_by_label("認証情報・プロジェクト・環境", exact=True)
    expect(key.locator("option:checked")).to_have_text(
        "照会用の個人キー（個人） · finance · 検証 · 短期Bearer"
    )
    expect(page.locator("#console-destination")).to_have_text("GET " + invoke)
    submit = page.get_by_role("button", name="この操作を実行", exact=True)
    output = page.locator("#console-call-response")
    calls: list[str] = []

    def respond(route: Route) -> None:
        calls.append(route.request.method)
        first = len(calls) == 1
        route.fulfill(
            status=200 if first else 403,
            headers={
                "x-request-id": "console-allowed" if first else "console-denied",
                "content-type": "text/plain; charset=utf-8",
            },
            body="合成の在庫応答" if first else "合成の操作拒否",
        )

    capture(page, "approved-console-denial-before", "商品・操作・キー・環境と送信先を確認")
    page.route("**" + invoke, respond)
    with page.expect_response(lambda response: response.url.endswith(invoke)) as allowed:
        submit.click()
    assert allowed.value.status == 200
    expect(output).to_have_class("code http-success")
    expect(output).to_contain_text("成功　HTTP 200")
    expect(output).to_contain_text("リクエストID　console-allowed")
    expect(output).to_contain_text("合成の在庫応答")
    expect(submit).to_be_enabled()
    with page.expect_response(lambda response: response.url.endswith(invoke)) as denied:
        submit.click()
    assert denied.value.status == 403
    expect(output, "[approved-console-denial-overwrites-success]").to_have_class("code http-failure")
    expect(output).to_contain_text("失敗　HTTP 403")
    expect(output).to_contain_text("リクエストID　console-denied")
    expect(output).to_contain_text("合成の操作拒否")
    expect(output).not_to_contain_text("console-allowed")
    expect(output).not_to_contain_text("合成の在庫応答")
    expect(submit).to_be_enabled()
    assert calls == ["GET", "GET"]
    capture(page, "approved-console-denial-after", "同じ選択のHTTP 403が前の成功を置き換える")
