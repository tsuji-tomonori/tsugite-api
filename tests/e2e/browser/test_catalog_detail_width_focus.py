"""同じ商品詳細を表示したまま、検索結果が隠れる幅へ変更する。"""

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
    """幅切替で消える検索結果にフォーカスがある場合だけ、詳細の戻るリンクに移す。"""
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
    side = page.get_by_role("navigation", name="検索結果", exact=True)
    side_link = side.get_by_role("link", name=other, exact=True)
    expect(side_link).to_be_visible()
    side_link.focus()
    expect(side_link).to_be_focused()
    capture_image(
        request.node, "catalog-resize-focus", page, "catalog-focus-wide", "検索結果にフォーカス"
    )
    page.set_viewport_size({"width": 1099, "height": 844})
    expect(side).to_be_hidden()
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    expect(back, "[catalog-responsive-focus] 消えた検索結果から戻るリンクに移す").to_be_focused()
    capture_image(
        request.node, "catalog-resize-focus", page, "catalog-focus-narrow", "戻るリンクにフォーカス"
    )
    page.set_viewport_size({"width": 1100, "height": 844})
    expect(side).to_be_visible()
    expect(back).to_be_focused()
    unrelated = page.get_by_role("combobox", name="表示モード")
    unrelated.focus()
    page.set_viewport_size({"width": 1099, "height": 844})
    expect(side).to_be_hidden()
    page.evaluate(
        "() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))"
    )
    expect(unrelated).to_be_focused()
    expect(page.get_by_role("heading", name=title, level=1, exact=True)).to_be_visible()
    back.press("Enter")
    expect(table.get_by_role("link", name=title, exact=True)).to_be_focused()
