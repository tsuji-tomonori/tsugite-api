"""管理者がカーソル式の名簿をキーボードで読み進め、開いた行に戻る。"""

from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Response, Route, expect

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


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390px・暗色で復帰する。")
        ),
        pytest.param(
            1440, "light", id="desktop-light", marks=pytest.mark.case_detail("通常幅・明色で復帰する。")
        ),
    ],
)
def test_member_cursor_retries_return_without_losing_row(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """名簿に戻ったときの一時障害を区別し、再試行で同じ検索・ページ・行に復帰する。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    prefix = "resume-retry-"
    usernames = [f"{prefix}{index:02d}@example.test" for index in range(42)]
    for username in usernames:
        api.post(
            "/api/members",
            headers=admin,
            json={"email": username, "full_name": "一覧 復帰", "project": "finance"},
        ).raise_for_status()
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_role("combobox", name="表示モード").select_option(mode)
    navigate(page, "ユーザー管理")
    search = page.get_by_label("ユーザー名の前方一致", exact=True)
    search.fill(prefix)
    with page.expect_response(is_roster) as first:
        search.press("Enter")
    cursor = first.value.json()["next"]
    assert cursor
    expected = {"prefix": [prefix], "cursor": [cursor]}
    pager = page.get_by_role("navigation", name="登録ユーザーのページ")
    with page.expect_response(is_roster) as second:
        pager.get_by_role("button", name="次へ", exact=True).press("Enter")
    assert second.value.ok
    table = page.get_by_role("table", name="登録ユーザー")
    expect(table.get_by_role("rowheader")).to_have_text(usernames[40:])
    row = table.get_by_role("row").filter(has_text=usernames[-1])
    link = row.get_by_role("link", name="権限・アカウントの詳細", exact=True)
    region = page.get_by_role("region", name="登録ユーザー", exact=True)
    link.focus()
    left = region.evaluate("el => el.scrollLeft")
    link.press("Enter")
    expect(page.get_by_role("heading", name=usernames[-1], exact=True)).to_be_visible()
    fail_next = True

    def transient(route: Route) -> None:
        nonlocal fail_next
        if fail_next and parse_qs(urlsplit(route.request.url).query) == expected:
            fail_next = False
            route.fulfill(status=503, json={"detail": "合成の一時障害"})
        else:
            route.continue_()

    page.route("**/api/members?*", transient)
    with page.expect_response(is_roster) as failed:
        page.get_by_role("link", name="ユーザー管理へ戻る", exact=True).press("Enter")
    assert failed.value.status == 503 and not fail_next
    expect(page.get_by_role("alert")).to_contain_text("ユーザー一覧を読み込めませんでした")
    expect(page.get_by_text("条件に一致するユーザーはいません。", exact=True)).to_have_count(0)
    expect(table).to_have_count(0)
    expect(search).to_have_value(prefix)
    retry = page.get_by_role("button", name="一覧を再試行", exact=True)
    capture(page, "member-retry-error", "一時障害と検索結果なしを区別し、検索条件を保持")
    with page.expect_response(is_roster) as restored:
        retry.press("Enter")
    assert restored.value.ok and parse_qs(urlsplit(restored.value.url).query) == expected
    expect(search).to_have_value(prefix)
    expect(pager.locator('[aria-current="page"]')).to_have_text("2")
    expect(table.get_by_role("rowheader")).to_have_text(usernames[40:])
    expect(link, "[member-retry-return-focus]").to_be_focused()
    assert region.evaluate("el => el.scrollLeft") == left and page.evaluate("scrollX") == 0
    capture(page, "member-retry-returned", "同じ条件とカーソルを再取得し、同じ行に復帰")

    # 条件を変えた場合は、未取得だった元の行を後から復元しない。
    link.press("Enter")
    expect(page.get_by_role("heading", name=usernames[-1], exact=True)).to_be_visible()
    fail_next = True
    with page.expect_response(is_roster) as again:
        page.get_by_role("link", name="ユーザー管理へ戻る", exact=True).press("Enter")
    assert again.value.status == 503
    expect(retry).to_be_visible()
    search.fill(usernames[-1])
    with page.expect_response(is_roster) as changed:
        search.press("Enter")
    assert changed.value.ok
    assert parse_qs(urlsplit(changed.value.url).query) == {"prefix": [usernames[-1]]}
    expect(table.get_by_role("rowheader")).to_have_text([usernames[-1]])
    expect(search).to_be_focused()
    expect(link, "[member-new-search-does-not-restore-old-focus]").not_to_be_focused()

    search.fill("matching-no-synthetic-users-")
    with page.expect_response(is_roster) as empty:
        search.press("Enter")
    assert empty.value.ok and empty.value.json()["items"] == []
    assert parse_qs(urlsplit(empty.value.url).query) == {"prefix": ["matching-no-synthetic-users-"]}
    expect(
        page.get_by_role("status").filter(has_text="条件に一致するユーザーはいません。")
    ).to_be_visible()
    expect(page.get_by_role("alert")).to_have_count(0)
    expect(retry).to_have_count(0)
    expect(table).to_have_count(0)

    search.fill(prefix)
    with page.expect_response(is_roster):
        search.press("Enter")
    expect(table.get_by_role("rowheader")).to_have_text(usernames[:40])
    expect(link).to_have_count(0)

    # 競合は一時障害と異なり、古いカーソルでは再試行しない。
    with page.expect_response(is_roster) as next_page:
        pager.get_by_role("button", name="次へ", exact=True).press("Enter")
    assert next_page.value.ok and parse_qs(urlsplit(next_page.value.url).query) == expected
    expect(link).to_be_visible()
    link.press("Enter")
    expect(page.get_by_role("heading", name=usernames[-1], exact=True)).to_be_visible()

    def stale_cursor(route: Route) -> None:
        assert parse_qs(urlsplit(route.request.url).query) == expected
        route.fulfill(status=409, json={"detail": "合成の名簿競合"})

    page.route("**/api/members?*", stale_cursor, times=1)
    with page.expect_response(is_roster) as conflict:
        page.get_by_role("link", name="ユーザー管理へ戻る", exact=True).press("Enter")
    assert conflict.value.status == 409
    expect(page.get_by_role("alert")).to_have_text(
        "一覧の内容が変更されました。検索条件を保って先頭から読み直してください。"
    )
    expect(page.get_by_text("条件に一致するユーザーはいません。", exact=True)).to_have_count(0)
    expect(table).to_have_count(0)
    expect(retry).to_have_count(0)
    expect(search).to_have_value(prefix)
    restart = page.get_by_role("button", name="先頭から読み直す", exact=True)
    expect(restart).to_be_visible()
    capture(page, "member-restart-conflict", "名簿の競合を再試行や該当なしと区別して案内")

    with page.expect_response(is_roster) as first_page:
        restart.press("Enter")
    assert first_page.value.ok
    assert parse_qs(urlsplit(first_page.value.url).query) == {"prefix": [prefix]}, (
        "[member-conflict-restarts-first-page]"
    )
    expect(search).to_have_value(prefix)
    expect(pager.locator('[aria-current="page"]')).to_have_text("1")
    expect(table.get_by_role("rowheader")).to_have_text(usernames[:40])
    expect(link).to_have_count(0)
    capture(page, "member-restarted-first", "同じ検索条件で先頭へ戻り、旧カーソルの行を選ばない")
