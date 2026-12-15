"""管理者がカーソル式の名簿をキーボードで読み進め、開いた行に戻る。"""

from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Response, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def is_roster(response: Response) -> bool:
    """個別の詳細照会ではなく、ページの取得を待つ。"""
    url = urlsplit(response.url)
    return (
        url.path == "/api/members"
        and response.request.method == "GET"
        and "subject_id" not in parse_qs(url.query)
    )


def test_member_cursor_restores_row(portal_session: PortalSession) -> None:
    """名簿の次ページで件数にフォーカスし、ブラウザー保存領域を書き換えずに同じ条件と行へ戻る。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    prefix = "clipboard-roster-"
    usernames = [f"{prefix}{index:02d}@example.test" for index in range(43)]
    for username in usernames:
        api.post(
            "/api/members",
            headers=admin,
            json={"email": username, "full_name": "試験 利用者", "project": "finance"},
        ).raise_for_status()
    page.set_viewport_size({"width": 390, "height": 844})
    open_portal(api, page, "管理者")
    navigate(page, "ユーザー管理")
    search = page.get_by_label("ユーザー名の前方一致", exact=True)
    search.fill(prefix)
    with page.expect_response(is_roster) as first:
        search.press("Enter")
    assert first.value.ok
    cursor = first.value.json()["next"]
    assert cursor
    pager = page.get_by_role("navigation", name="登録ユーザーのページ")
    with page.expect_response(is_roster) as second:
        pager.get_by_role("button", name="次へ", exact=True).press("Enter")
    expected = {"prefix": [prefix], "cursor": [cursor]}
    assert second.value.ok and parse_qs(urlsplit(second.value.url).query) == expected
    expect(pager.locator('[aria-current="page"]')).to_have_text("2")
    results = page.get_by_text("このページの該当ユーザー　3件", exact=True)
    expect(results, "[member-page-results-focus] 次ページの結果を読み始められる").to_be_focused()

    table = page.get_by_role("table", name="登録ユーザー", exact=True)
    region = page.get_by_role("region", name="登録ユーザー", exact=True)
    expect(table.get_by_role("rowheader")).to_have_text(usernames[40:])
    target = table.get_by_role("row").filter(has_text=usernames[-1])
    detail = target.get_by_role("link", name="権限・アカウントの詳細", exact=True)
    # アプリの復帰処理とは別に、ブラウザーから一時的な書き込みも観測する。
    session = page.context.new_cdp_session(page)
    changes: list[str] = []
    for event in (
        "domStorageItemAdded",
        "domStorageItemRemoved",
        "domStorageItemUpdated",
        "domStorageItemsCleared",
    ):
        session.on("DOMStorage." + event, lambda _, kind=event: changes.append(kind))
    session.send("DOMStorage.enable")
    # 保存値はブラウザーから取り出さず、比較結果だけを受け取る。
    unchanged = page.evaluate_handle("""() => {
        const snapshot = () => JSON.stringify([localStorage, sessionStorage].map(store =>
            Object.keys(store).sort().map(key => [key, store.getItem(key)])));
        const initial = snapshot();
        return () => snapshot() === initial;
    }""")

    def check_storage() -> None:
        assert unchanged.evaluate("same => same()"), "[member-storage-values]"
        assert not changes, "[member-storage-writes]"
        assert page.evaluate("history.state == null"), "[member-history-state]"

    for width, height in ((390, 844), (1440, 900)):
        page.set_viewport_size({"width": width, "height": height})
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "false" if width == 390 else "true"
        )
        detail.focus()
        left = region.evaluate("el => el.scrollLeft")
        if width == 390:
            assert left > 0
        assert page.evaluate("scrollX") == 0
        for by_history in (False, True):
            position = detail.bounding_box()
            assert position is not None
            detail.press("Enter")
            expect(page.get_by_role("heading", name=usernames[-1], exact=True)).to_be_visible()
            check_storage()
            with page.expect_response(is_roster) as restored:
                if by_history:
                    page.go_back()
                else:
                    page.get_by_role("link", name="ユーザー管理へ戻る", exact=True).press("Enter")
            assert restored.value.ok and parse_qs(urlsplit(restored.value.url).query) == expected
            expect(search).to_have_value(prefix)
            expect(pager.locator('[aria-current="page"]')).to_have_text("2")
            expect(table.get_by_role("rowheader")).to_have_text(usernames[40:])
            expect(detail).to_be_focused()
            check_storage()
            returned = detail.bounding_box()
            assert region.evaluate("el => el.scrollLeft") == left and page.evaluate("scrollX") == 0
            assert returned is not None and abs(returned["y"] - position["y"]) <= 2
        if width == 390:
            capture(page, "member-cursor-return", "名簿の2ページ目で同じ検索条件と選択行に復帰")
    unchanged.dispose()
    session.detach()
