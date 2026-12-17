"""利用審査への共有リンクをコピーして同じ審査を開き、ボードに戻る。"""

import re

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で共有リンクを確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で共有リンクを確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で共有リンクを確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で共有リンクを確認する。"),
        ),
    ),
)
def test_task_review_link_roundtrip(portal_session: PortalSession, width: int, mode: str) -> None:
    """提供者は利用審査の共有リンクを別タブで開け、元のタスク位置を失わない。"""
    api, page, capture = portal_session
    owner, requester = (headers(api, role) for role in ("provider", "consumer"))
    title = "共有対象の在庫照会API"
    resource, _ = publish(api, owner, {**FORM, "name": title})
    purpose = "次回の棚卸し作業"
    application = (
        api.post(
            resource + "/requests",
            headers=requester,
            json={"project": "finance", "environment": "sandbox", "reason": purpose},
        )
        .raise_for_status()
        .json()
    )
    assert application["status"] == "pending"
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "自分の対応待ち")
    scope = page.get_by_label("審査タスクの表示")
    scope.select_option("project/supply")
    pending = page.locator("#task-filter-要対応")
    pending.press("Enter")
    expect(pending).to_have_attribute("aria-pressed", "true")
    lane = page.get_by_role("region", name="要対応", exact=True)
    ticket = lane.get_by_role("button", name=re.compile(title))
    ticket.scroll_into_view_if_needed()
    assert (before := ticket.bounding_box()) is not None
    capture(page, "review-link-before", "提供者の要対応列で対象の利用審査を開く前")
    ticket.press("Enter")
    detail = page.get_by_role("region", name="タスク詳細", exact=True)
    expect(detail.get_by_role("heading", name=title, exact=True)).to_be_visible()
    shared_url = page.url
    key_match = re.search(
        r"/#/tasks/(REV-[0-9a-f]{32})/access/" + re.escape(application["id"]) + r"$", shared_url
    )
    assert key_match is not None
    key = key_match[1]
    origin = str(api.base_url).rstrip("/")
    page.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=origin)
    detail.get_by_role("button", name="タスクキー・件名・リンクをコピー").press("Enter")
    expect(page.get_by_text("✓ タスクキー・件名・リンクをコピーしました", exact=True)).to_be_visible()
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied.splitlines() == [f"[{key}] {title}", shared_url], "[task-review-link]"
    capture(page, "review-link-copied", "タスクキー・件名・リンクのコピー成功")

    browser = page.context.browser
    assert browser
    tab = browser.new_page()
    try:
        tab.set_viewport_size({"width": width, "height": 844})
        tab.goto(copied.splitlines()[1])
        tab.get_by_role("button", name="提供チーム", exact=True).press("Enter")
        tab.get_by_label("表示モード").select_option(mode)
        expect(tab.locator("html")).to_have_attribute("data-mode", mode)
        shared = tab.get_by_role("region", name="タスク詳細", exact=True)
        expect(shared.get_by_role("heading", name=title, exact=True)).to_be_visible()
        expect(shared).to_contain_text(key)
        expect(shared).to_contain_text(purpose)
        expect(shared.get_by_label("判断理由")).to_have_value("")
        capture(tab, "review-link-direct", "別タブの直接遷移で同じ利用審査を確認")
    finally:
        tab.close()

    page.go_back()
    expect(scope).to_have_value("project/supply")
    expect(pending).to_have_attribute("aria-pressed", "true")
    expect(ticket).to_be_focused()
    assert (after := ticket.bounding_box()) is not None
    assert abs(after["y"] - before["y"]) <= 1
    capture(page, "review-link-return", "ブラウザーで戻ると元の列とカードにフォーカス")
