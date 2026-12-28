"""同じ公開仕様のパス入力を、送信せずAPIクライアントに引き継ぐ。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES
from tests.support.video import detail as video_detail

__all__ = ["portal_session"]

VIEWS = tuple(
    pytest.param(width, theme, id=identifier, marks=pytest.mark.case_detail(f"{width}pxの{theme}"))
    for identifier, width, theme in DEFAULT_CAPTURE_CASES
)


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_console_hands_off_path_without_sending(
    portal_session: PortalSession,
    request: pytest.FixtureRequest,
    width: int,
    theme: str,
) -> None:
    """同じ版の承認操作でSKUを保持するが、送信前・別画面・再読込では送信も再保存もしない。"""
    api, page, _ = portal_session
    owner, consumer = (headers(api, role) for role in ("provider", "consumer"))
    title, slug, sku = "合成倉庫在庫", "chapter07-stock-handoff", "TS-01"
    spec = {
        "openapi": "3.0.3",
        "info": {"title": title, "version": "1.0.0"},
        "paths": {
            "/items": {"get": {"responses": {"200": {"description": "在庫一覧"}}}},
            "/items/{sku}": {
                "get": {
                    "summary": "商品の詳細を取得",
                    "parameters": [
                        {
                            "name": "sku",
                            "in": "path",
                            "required": True,
                            "schema": {"type": "string"},
                            "example": "EXAMPLE-SKU",
                        }
                    ],
                    "responses": {"200": {"description": "このSKUの在庫数"}},
                }
            },
        },
    }
    resource, asset = publish(
        api, owner, {**FORM, "name": title, "slug": slug, "spec": spec, "base_path": "/warehouse-stock"}
    )
    grant = (
        api.post(
            resource + "/requests",
            headers=consumer,
            json={"project": "finance", "environment": "production", "reason": "商品の在庫を照会する"},
        )
        .raise_for_status()
        .json()
    )
    api.post(
        "/api/requests/" + grant["id"],
        headers=owner,
        json={"action": "approve", "revision": grant["revision"], "reason": "用途を確認"},
    ).raise_for_status()
    api.post(
        "/api/credentials",
        headers=consumer,
        json={
            "name": "合成棚卸し照会",
            "project": "finance",
            "kind": "personal",
            "mode": "bearer",
            "api_ids": [asset["id"]],
        },
    ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 940})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    before_history = page.evaluate("localStorage.getItem('tsugite:consumer:calls')")
    traffic: list[tuple[str, str]] = []

    def observe(outgoing: Request) -> None:
        """業務の書き込みと既存ゲートウェイへの送信だけを数える。"""
        path = urlsplit(outgoing.url).path
        if path.startswith("/api/invoke/") or (
            path.startswith("/api/")
            and path != "/api/client-events"
            and outgoing.method in {"PUT", "POST", "PATCH", "DELETE"}
        ):
            traffic.append((outgoing.method, path))

    page.on("request", observe)
    path_input = page.locator("#console-panel-approved").get_by_label("sku（path）", exact=True)
    notice = page.get_by_text("商品・環境・操作とパスの入力を引き継ぎました。", exact=True)
    result = page.locator("#console-call-response")

    def from_specification(*, first: bool = False) -> None:
        """公開仕様の同じGET操作にSKUを入力し、既存の導線を開く。"""
        navigate(page, "APIカタログ")
        page.get_by_role("link", name=title, exact=True).click()
        summary = page.locator("summary[aria-label^='GET /items/{sku}']")
        operation = summary.locator("..")
        source = operation.get_by_label("sku（path）", exact=True)
        if not source.is_visible():
            summary.press("Enter")
        expect(operation).to_contain_text("このSKUの在庫数")
        operation.get_by_label("利用する認証情報と環境").select_option(
            label="合成棚卸し照会（個人） · finance · 本番 · 短期Bearer"
        )
        source.fill(sku)
        transfer = operation.get_by_role("button", name="この操作をAPIクライアントで試す", exact=True)
        if first:
            video_detail("open-client", transfer)
        transfer.press("Enter")
        expect(page.get_by_label("API商品", exact=True)).to_have_value(asset["id"])
        expect(page.get_by_label("OpenAPIの操作")).to_have_value("GET /items/{sku}")
        expect(page.get_by_text("対象環境　本番 · finance", exact=True)).to_be_visible()
        expect(path_input, "[console-path-transfer]").to_have_value(sku)
        expect(notice).to_be_visible()

    navigate(page, "APIカタログ")
    page.get_by_role("link", name=title, exact=True).click()
    summary = page.locator("summary[aria-label^='GET /items/{sku}']")
    expect(summary).to_be_visible()
    expect(page.get_by_text("利用する操作を選ぶと、説明と呼び出し欄が表示されます。")).to_be_visible()
    expect(page.locator("details.doc-operation[open]")).to_have_count(0)
    expect(summary.locator("..").get_by_label("sku（path）", exact=True)).to_be_hidden()
    assert not traffic
    capture_image(
        request.node,
        request.node.name,
        page,
        "approved-operation-before-expand",
        "承認済みの仕様から操作を選ぶ前、未実行",
    )
    capture_scene(request.node, page, 441, 0, "consumer", summary)
    from_specification(first=True)
    location = page.url
    route, _, query = urlsplit(location).fragment.partition("?")
    assert route == "/console/" + asset["id"]
    assert parse_qs(query) == {
        "operation": ["GET /items/{sku}"],
        "env": ["production"],
        "project": ["finance"],
    }
    expect(result).to_have_text("まだ送信していません。")
    assert (
        not traffic and page.evaluate("localStorage.getItem('tsugite:consumer:calls')") == before_history
    )
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if width == 390:
        assert page.evaluate("innerWidth") == 390
    path_input.scroll_into_view_if_needed()
    capture_scene(request.node, page, 441, 12, "consumer", path_input)
    capture_image(
        request.node,
        request.node.name,
        page,
        "console-path-handoff-before-send",
        "同じ商品・承認環境・GET操作のパスを引き継ぎ、まだ送信していない",
    )
    page.reload()
    expect(path_input).to_have_value("", timeout=30000)
    expect(notice).to_have_count(0)
    assert not traffic

    from_specification()
    navigate(page, "APIカタログ")
    page.goto(location)
    expect(path_input).to_have_value("", timeout=30000)
    expect(notice).to_have_count(0)
    assert not traffic

    from_specification()
    target = f"/api/invoke/{slug}/production/finance/items/{sku}"
    with page.expect_response(lambda response: urlsplit(response.url).path == target) as reply:
        page.get_by_role("button", name="この操作を実行", exact=True).press("Enter")
    assert reply.value.status == 200 and reply.value.json() == {"sku": sku, "stock": 12}
    expect(result).to_contain_text(reply.value.headers["x-request-id"])
    assert [call for call in traffic if call[1].startswith("/api/invoke/")] == [("GET", target)]
