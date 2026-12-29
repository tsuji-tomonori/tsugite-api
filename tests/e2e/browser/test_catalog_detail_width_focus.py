"""商品詳細の間隔と画面幅を変えた場合の操作位置を確認する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


def test_resize_keeps_keyboard_position(
    portal_session: PortalSession, request: pytest.FixtureRequest
) -> None:
    """画面幅を変えてもAPI操作の開閉状態とフォーカスを保ち、見出し・操作・説明の間に余白を設ける。"""
    api, page, _ = portal_session
    page.set_viewport_size({"width": 1440, "height": 844})
    provider = headers(api, "provider")
    title, other = "在庫照会", "倉庫一覧"
    _, asset = publish(api, provider, {**FORM, "name": title})
    publish(api, provider, {**FORM, "name": other, "slug": "store-list"})
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    table = page.get_by_role("table", name="API一覧")
    table.get_by_role("link", name=title, exact=True).press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/api/" + asset["id"])
    heading = page.get_by_role("heading", name="API操作一覧", exact=True)
    operation = page.locator(".doc-operation").first
    summary = operation.locator(":scope > summary")
    expect(heading).to_be_visible()
    expect(operation.locator(".operation-definition")).to_be_visible()
    summary.focus()
    for width in (1440, 390, 1100):
        page.set_viewport_size({"width": width, "height": 844})
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "false" if width == 390 else "true"
        )
        expect(page.locator(".content .paired-list")).to_have_count(0)
        expect(summary, "[catalog-responsive-focus]").to_be_focused()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        title_box, row, body = (
            part.bounding_box()
            for part in (heading, summary, operation.locator(".operation-definition"))
        )
        assert title_box and row and body
        assert row["y"] - title_box["y"] - title_box["height"] >= 16, "[operation-heading-space]"
        assert row["height"] >= 44 and body["y"] - row["y"] - row["height"] >= 16, (
            "[operation-body-space] 操作名と引数や応答を離す"
        )
        if width != 1100:
            heading.evaluate("element => element.scrollIntoView({block: 'center'})")
            capture_image(
                request.node,
                "catalog-resize-focus",
                page,
                "catalog-focus-wide" if width == 1440 else "catalog-focus-narrow",
                f"{width}pxでAPI操作一覧の余白と操作位置を確認",
            )
    summary.press("Space")
    expect(operation.locator(".operation-definition")).to_be_hidden()
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    back.press("Enter")
    expect(table.get_by_role("link", name=title, exact=True)).to_be_focused()
