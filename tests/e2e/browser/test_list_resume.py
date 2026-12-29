"""番号式とカーソル式の一覧で、選択した行への復帰を実画面で確認する。"""

from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import Route, expect

from tests.e2e.browser.test_layout import assert_action_spacing
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.list_layout import visible_table_ratio

__all__ = ["portal_session"]


def test_directory_resume(portal_session: PortalSession) -> None:
    """降順の部署一覧の2ページ目で選択を切り替え、狭幅でも元の表と対象に戻れる。"""
    api, page, capture = portal_session
    actor = headers(api, "admin")
    for i in range(20):
        api.put(
            f"/api/workspace/units/section{i:02}",
            headers=actor,
            json={"kind": "department", "name": f"企画部{i:02}"},
        ).raise_for_status()
    page.set_viewport_size({"width": 1440, "height": 900})
    open_portal(api, page, "管理者")
    navigate(page, "部署")
    page.get_by_role("button", name="名称（昇順）").click()
    table = page.get_by_role("table", name="部署一覧")
    expect(table.locator("th[aria-sort]")).to_have_attribute("aria-sort", "descending")
    page.get_by_role("link", name="次へ", exact=True).click()
    expect(table.get_by_role("link").first).to_have_text("企画部09")
    origin = page.url
    target = table.get_by_role("link", name="企画部02")
    target.press("Enter")
    side = page.get_by_role("navigation", name="部署一覧")
    expect(side.locator('[aria-current="page"]')).to_have_text("企画部02")
    side.get_by_role("link", name="企画部03").press("Enter")
    expect(side.locator('[aria-current="page"]')).to_have_text("企画部03")
    heading = page.get_by_role("heading", name="企画部03", exact=True)
    left, right = side.bounding_box(), heading.bounding_box()
    assert left and right and left["x"] + left["width"] < right["x"]
    assert_action_spacing(page)
    capture(page, "directory-pair", "一覧の選択行と右側の部署詳細")
    back = page.get_by_role("link", name="部署一覧へ戻る", exact=True)
    expect(back, "[directory-resume-page]").to_have_attribute("href", "#/departments/page/2")
    detail_url = page.url
    selected = side.get_by_role("link", name="企画部03")
    selected.focus()
    expect(selected).to_be_focused()
    page.set_viewport_size({"width": 390, "height": 844})
    expect(side).to_be_hidden()
    expect(back, "[paired-list-resize-focus]").to_be_focused()
    expect(page).to_have_url(detail_url)
    expect(heading).to_be_visible()
    capture(page, "directory-resize-return", "390pxで非表示になった一覧の操作位置を戻るリンクへ移す")
    back.press("Enter")
    expect(page).to_have_url(origin)
    expect(table.get_by_role("link", name="企画部03")).to_be_focused()
    page.evaluate("document.activeElement.blur()")
    page.set_viewport_size({"width": 390, "height": 844})
    region = page.get_by_role("region", name="部署一覧")
    page.evaluate("""async () => {
      const frame = () => new Promise(requestAnimationFrame);
      await frame();
      await frame();
      window.scrollTo({top: 0, behavior: 'instant'});
      await frame();
    }""")
    expect(table.locator("thead")).to_be_visible()
    assert page.evaluate("scrollY") == 0
    assert visible_table_ratio(table) >= 0.70
    assert region.evaluate("el => el.scrollWidth > el.clientWidth")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    target.focus()
    pinned = target.evaluate("el => el.getBoundingClientRect().left")
    region.evaluate("el => el.scrollLeft = 120")
    top = target.evaluate("el => el.getBoundingClientRect().top")
    target.press("Enter")
    expect(page.get_by_role("heading", name="企画部02", exact=True)).to_be_visible()
    expect(side).to_be_hidden()
    back.press("Enter")
    expect(target).to_be_focused()
    assert abs(target.evaluate("el => el.getBoundingClientRect().top") - top) <= 2
    assert region.evaluate("el => el.scrollLeft") == 120
    assert abs(target.evaluate("el => el.getBoundingClientRect().left") - pinned) <= 1
    expect(table.locator("th[aria-sort]")).to_have_attribute("aria-sort", "descending")
    capture(page, "directory-return", "390pxで降順と2ページ目、表の横位置、フォーカスを復元")
    create = page.get_by_role("link", name="部署を作成")
    create.click()
    page.get_by_role("link", name="キャンセル").click()
    expect(page).to_have_url(origin)
    expect(create).to_be_focused()


def test_cursor_resume(portal_session: PortalSession) -> None:
    """検索後の名簿で次のカーソルから詳細を開き、同じ条件で再取得した行だけに復帰する。"""
    api, page, capture = portal_session
    queries = []

    def directory(route: Route) -> None:
        params = parse_qs(urlsplit(route.request.url).query)
        queries.append(params)
        key = params.get("subject_id", ["u2" if params.get("cursor") else "u1"])[0]
        row = {"subject": key, "username": "team-" + key, "admin": False, "project": "finance"}
        route.fulfill(
            json={"items": [row], "next": "next-member" if key == "u1" else "", "projects": ["finance"]}
        )

    page.set_viewport_size({"width": 1440, "height": 900})
    page.route("**/api/members?*", directory)
    open_portal(api, page, "管理者")
    navigate(page, "ユーザー管理")
    prefix = page.get_by_label("ユーザー名の前方一致")
    prefix.fill("team-")
    page.get_by_role("button", name="検索", exact=True).click()
    pager = page.get_by_role("navigation", name="登録ユーザーのページ")
    pager.get_by_role("button", name="次へ").click()
    row = page.get_by_role("row").filter(has_text="team-u2")
    link = row.get_by_role("link", name="権限・アカウントの詳細")
    expect(link).to_be_in_viewport(ratio=1)
    link.press("Enter")
    back = page.get_by_role("link", name="ユーザー管理へ戻る")
    expect(back).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    back.press("Enter")
    expect(link, "[cursor-resume-focus]").to_be_focused()
    expect(prefix).to_have_value("team-")
    expect(pager.locator('[aria-current="page"]')).to_have_text("2")
    assert queries[-1] == {"cursor": ["next-member"], "prefix": ["team-"]}
    region = page.get_by_role("region", name="登録ユーザー", exact=True)
    expect(link, "[cursor-return-visible]").to_be_in_viewport(ratio=1)
    assert region.evaluate("el => el.scrollLeft") > 0
    assert page.evaluate("scrollX") == 0
    capture(page, "cursor-return", "検索条件と次のカーソルを保ち、同じ利用者に復帰")
    link.press("Enter")
    expect(back).to_be_visible()
    page.route(
        "**/api/members?*", lambda route: route.fulfill(status=403, json={"detail": "閲覧不可"}), times=1
    )
    back.press("Enter")
    expect(page.get_by_role("alert")).to_contain_text("閲覧する権限がありません")
    expect(row).to_have_count(0)
    expect(page.get_by_role("button", name="一覧を再試行")).to_have_count(0)


def test_application_resume(portal_session: PortalSession) -> None:
    """検索結果から利用申請を開いて詳細へ戻った後も、検索条件と元の商品行を復元する。"""
    api, page, capture = portal_session
    _, asset = publish(api, headers(api, "provider"), {**FORM, "name": "Warehouse Stock"})
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    search = page.get_by_label("キーワードで検索")
    search.fill("Warehouse")
    search.press("Enter")
    expect(page.get_by_role("button", name="条件をクリア", exact=True)).to_be_visible()
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/catalog?q=Warehouse")
    link = page.locator(f'.result-table a[href="#/api/{asset["id"]}"]')
    link.press("Enter")
    page.get_by_role("link", name="利用申請へ進む", exact=True).press("Enter")
    expect(page.get_by_role("heading", name="利用申請", exact=True)).to_be_visible()
    back = page.get_by_role("link", name="APIカタログへ戻る", exact=True)
    expect(back, "[application-list-origin]").to_have_attribute("href", "#/catalog?q=Warehouse")
    page.get_by_role("link", name="APIの詳細に戻る").press("Enter")
    expect(page.get_by_role("heading", name="Warehouse Stock", level=1)).to_be_focused()
    back.press("Enter")
    expect(search).to_have_value("Warehouse")
    expect(link).to_be_focused()
    capture(page, "application-return", "申請を確定せず、検索した商品に復帰")


def check_named_directory_resume(
    portal_session: PortalSession, root: str, label: str, key: str, title: str, prefix: str
) -> None:
    """画面幅と配色ごとに同じ2ページ目の詳細を往復し、一覧の位置を確かめる。"""
    api, page, capture = portal_session
    page.get_by_role("button", name="名称（昇順）").click()
    table = page.get_by_role("table", name=label + "一覧")
    sort = table.locator("th[aria-sort]")
    expect(sort).to_have_attribute("aria-sort", "descending")
    page.get_by_role("link", name="次へ", exact=True).click()
    origin = str(api.base_url).rstrip("/") + f"/#/{root}/page/2"
    expect(page).to_have_url(origin)
    target = table.get_by_role("link", name=title, exact=True)
    side = page.get_by_role("navigation", name=label + "一覧")
    for width, height in ((1440, 900), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for theme in ("light", "dark"):
            page.get_by_label("表示モード").select_option(theme)
            expect(page.locator("html")).to_have_attribute("data-mode", theme)
            expect(target).to_be_visible()
            page.evaluate("""async () => {
                window.scrollTo({top: 0, behavior: 'instant'});
                await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
            }""")
            assert visible_table_ratio(table) >= 0.70, (width, theme)
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            target.focus()
            region = page.get_by_role("region", name=label + "一覧")
            if width == 390:
                region.evaluate("el => el.scrollLeft = 120")
                assert region.evaluate("el => el.scrollLeft") == 120
            top = target.evaluate("el => el.getBoundingClientRect().top")
            target.press("Enter")
            expect(page).to_have_url(str(api.base_url).rstrip("/") + f"/#/{root}/detail/{key}")
            heading = page.get_by_role("heading", name=title, exact=True)
            expect(heading).to_be_visible()
            if width == 1440:
                expect(side.locator('[aria-current="page"]')).to_have_text(title)
                left, right = side.bounding_box(), heading.bounding_box()
                assert left and right and left["x"] + left["width"] < right["x"]
            else:
                expect(side).to_be_hidden()
            capture(page, f"{prefix}-detail-{width}-{theme}", f"降順2ページ目から開いた{title}の詳細")
            back = page.get_by_role("link", name=label + "一覧へ戻る", exact=True)
            expect(back).to_have_attribute("href", f"#/{root}/page/2")
            back.press("Enter")
            expect(page).to_have_url(origin)
            expect(target).to_be_focused()
            expect(sort).to_have_attribute("aria-sort", "descending")
            assert abs(target.evaluate("el => el.getBoundingClientRect().top") - top) <= 2
            if width == 390:
                assert region.evaluate("el => el.scrollLeft") == 120
            capture(page, f"{prefix}-return-{width}-{theme}", f"降順2ページ目の{title}に復帰")


def test_project_directory_resume(portal_session: PortalSession) -> None:
    """降順のプロジェクト一覧の2ページ目で、明暗と画面幅ごとに詳細と選択行を往復する。"""
    api, page, _ = portal_session
    actor = headers(api, "admin")
    for i in range(23):
        api.put(
            f"/api/workspace/units/p{i:02}",
            headers=actor,
            json={"kind": "project", "name": f"計画{i:02}"},
        ).raise_for_status()
    open_portal(api, page, "管理者")
    navigate(page, "プロジェクト")
    check_named_directory_resume(portal_session, "projects", "プロジェクト", "p09", "計画09", "project")
    table = page.get_by_role("table", name="プロジェクト一覧")
    row = table.get_by_role("row").filter(has=page.get_by_role("link", name="計画09", exact=True))
    expect(row.get_by_role("cell").first).to_have_text("p09")


def test_attribute_directory_resume(portal_session: PortalSession) -> None:
    """降順の属性値一覧の2ページ目から、詳細を開いた同じ行と位置に復帰する。"""
    api, page, _ = portal_session
    actor = headers(api, "admin")
    api.put(
        "/api/workspace/metadata/employment",
        headers=actor,
        json={"label": "雇用区分", "public_values": True},
    ).raise_for_status()
    for index in (20, *range(20), *range(21, 24)):
        parent = {"parent": "value20"} if index in (0, 1) else {}
        api.put(
            f"/api/workspace/units/value{index:02}",
            headers=actor,
            json={"kind": "employment", "name": f"区分{index:02}", **parent},
        ).raise_for_status()
    open_portal(api, page, "管理者")
    navigate(page, "属性一覧")
    fields = page.get_by_role("table", name="メタデータ項目")
    fields.get_by_role("link", name="雇用区分", exact=True).press("Enter")
    check_named_directory_resume(
        portal_session, "attributes/employment", "雇用区分", "value09", "区分09", "attribute"
    )
    table = page.get_by_role("table", name="雇用区分一覧")
    expect(table.get_by_role("columnheader")).to_have_text(
        ["名称（降順）", "識別子", "上位の値", "自分の所属"]
    )
    row = table.get_by_role("row").filter(has=page.get_by_role("link", name="区分09", exact=True))
    expect(row.get_by_role("cell").first).to_have_text("value09")
