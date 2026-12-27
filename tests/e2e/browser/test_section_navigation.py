"""画面を移動しても関連ページのタブが同じ位置と順序に残ることを確認する。"""

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from playwright.sync_api import Locator, Page, Request, Route, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import choose_view, navigate

__all__ = ["portal_session"]


@contextmanager
def pending_tab(page: Page, link: Locator) -> Iterator[None]:
    """選んだタブの応答を止め、画面の切り替え途中を検証できるようにする。"""
    held: list[Route] = []
    page.route("**/api/me", lambda route: held.append(route), times=1)
    with page.expect_request("**/api/me"):
        link.press("Enter")
    try:
        expect(page.locator(".content").get_by_role("status")).to_have_text("読み込み中…")
        yield
    finally:
        held[0].continue_()


def follow_tabs(page: Page, group: str, labels: list[str], visit: list[str]) -> None:
    """タブをキーボード操作し、順序・位置・現在地とページ幅を移動ごとに検証する。"""
    bar = page.get_by_role("navigation", name=group, exact=True)
    links = bar.get_by_role("link")
    expect(links).to_have_text(labels)
    start = bar.bounding_box()
    assert start
    for label in visit:
        link = bar.get_by_role("link", name=label, exact=True)
        with pending_tab(page, link):
            expect(links).to_have_text(labels)
            assert bar.bounding_box() == start, f"[section-tab-pending] {group} {label}"
        expect(bar.locator('[aria-current="page"]:visible'), "[section-tab-current]").to_have_text(label)
        expect(links).to_have_text(labels)
        expect(link, "[section-tab-focus]").to_be_focused()
        assert bar.bounding_box() == start, f"[section-tab-position] {group} {label}"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


@pytest.mark.parametrize(
    ("width", "role", "mode"),
    [
        pytest.param(
            390,
            "利用チーム",
            "dark",
            id="mobile-user",
            marks=pytest.mark.case_detail("スマートフォンで利用者がタスクと問い合わせを往復する"),
        ),
        pytest.param(
            1440,
            "管理者",
            "light",
            id="desktop-admin",
            marks=pytest.mark.case_detail("PCで管理者が運営あての問い合わせとタスクを往復する"),
        ),
    ],
)
def test_task_pages_keep_navigation(
    portal_session: PortalSession, width: int, role: str, mode: str
) -> None:
    """タスクから問い合わせを経て戻っても、閲覧できる全タブの順序と位置を保つ。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, role)
    page.get_by_label("表示モード").select_option(mode)
    navigate(page, "自分の対応待ち")
    labels = ["対応待ち", "自分の申請", "判断履歴", "完了", "問い合わせ", "提供元への問い合わせ"]
    follow_tabs(page, "タスクの表示", labels, labels[1:5])
    expect(page.get_by_role("heading", level=1, name="問い合わせ", exact=True)).to_be_visible()
    if role == "利用チーム":
        expect(page.get_by_text("問い合わせはありません。", exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollHeight <= innerHeight"), (
            "[section-empty-height] 空の一覧でヘッダーの折り返し分だけ余計にスクロールする"
        )
    capture(page, "task-inquiries-tabs", "タスクから問い合わせに移った後の共通タブと現在地")
    if role == "管理者":
        choose_view(page, "inquiry-scope", "mine")
    page.get_by_role("link", name="新しい問い合わせ", exact=True).press("Enter")
    expect(page.get_by_label("問い合わせ内容")).to_be_visible()
    tabs = page.get_by_role("navigation", name="タスクの表示")
    expect(tabs.get_by_role("link")).to_have_text(labels)
    expect(tabs.locator('[aria-current="page"]')).to_have_text("問い合わせ")
    tabs.get_by_role("link", name="問い合わせ", exact=True).press("Enter")
    expect(page.get_by_role("link", name="新しい問い合わせ", exact=True)).to_be_visible()
    follow_tabs(page, "タスクの表示", labels, [labels[-1], labels[0]])
    expect(page.get_by_label("審査タスクの表示")).to_be_visible()
    if role == "利用チーム":
        switch_during_read(page, labels)
    navigate(page, "通知")
    if role == "管理者":
        notice = ["受信した通知", "利用者に通知を送る"]
        follow_tabs(page, "通知の表示", notice, notice[::-1])
    else:
        expect(page.locator('.content a[href="#/notifications/create"]')).to_have_count(0)


def switch_during_read(page: Page, labels: list[str]) -> None:
    """取得中もタブを操作でき、遅い応答の後に最後に選んだ一覧を読み込む。"""
    tabs = page.get_by_role("navigation", name="タスクの表示")
    previous = tabs.get_by_role("link", name="自分の申請", exact=True)
    latest = tabs.get_by_role("link", name="問い合わせ", exact=True)
    requests: list[Request] = []
    with pending_tab(page, previous):
        expect(tabs.get_by_role("link")).to_have_text(labels)
        expect(previous).to_be_focused()
        page.on("request", lambda request: requests.append(request))
        latest.press("Enter")
        page.wait_for_url("**/#/inquiries")
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    assert any("/api/inquiries?" in req.url for req in requests), "[section-tab-latest]"
    expect(latest).to_have_attribute("aria-current", "page")
    expect(latest).to_be_focused()
    expect(page.get_by_text("問い合わせはありません。", exact=True)).to_be_visible()


def test_directory_pages_keep_navigation(portal_session: PortalSession) -> None:
    """狭幅でもユーザー・管理者・属性および組織のタブを往復し、絞り込みと現在地を一致させる。"""
    api, page, capture = portal_session
    page.set_viewport_size({"width": 320, "height": 844})
    open_portal(api, page, "管理者")
    navigate(page, "ユーザー管理")
    labels = ["ユーザー", "管理者", "属性一覧"]
    group = "利用者・組織の表示"
    follow_tabs(page, group, labels, ["管理者"])
    expect(page.locator("#member-scope")).to_have_value("admin")
    expect(page.get_by_role("rowheader", name="consumer", exact=True)).to_have_count(0)
    search = page.get_by_label("ユーザー名の前方一致", exact=True)
    search.fill("admin")
    with page.expect_response("**/api/members?*"):
        search.press("Enter")
    detail = page.get_by_role("link", name="権限・アカウントの詳細", exact=True).first
    detail.press("Enter")
    back = page.get_by_role("link", name="ユーザー管理へ戻る", exact=True)
    expect(back).to_have_attribute("href", "#/members?scope=admin")
    back.press("Enter")
    expect(detail).to_be_focused()
    expect(search).to_have_value("admin")
    expect(page.locator("#member-scope")).to_have_value("admin")
    follow_tabs(page, group, labels, ["属性一覧", "ユーザー"])
    expect(search).to_have_value("")
    expect(page.locator("#member-scope")).to_have_value("")
    username = page.get_by_role("rowheader", name="consumer", exact=True)
    expect(username).to_be_visible()
    assert username.evaluate("""cell => {
        const name = document.createRange();
        name.selectNodeContents(cell);
        return name.getClientRects().length === 1;
    }"""), "[member-name-width] 短いユーザー名が折り返される"
    capture(page, "member-tabs-narrow", "狭幅で属性一覧から全ユーザーの一覧へ復帰")
    navigate(page, "部署")
    follow_tabs(page, "組織の表示", ["部署", "プロジェクト"], ["プロジェクト", "部署"])
