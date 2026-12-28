"""招待時の氏名と本人が編集した表示名を兼務先で確認し、変更の監査記録を確かめる。"""

import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import Request, expect, sync_playwright

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.e2e.browser.test_workspace_console import menu
from tests.support.catalog import headers
from tests.support.catalog_journey import browser_evidence, open_guide_action
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES
from tests.support.video import detail as video_detail

__all__ = ["portal_session"]


def test_member_profile_management(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """管理者が招待時に氏名を入力し、本人の表示名とともに兼務先に表示して監査を確認する。"""
    email = "profile-browser@example.test"
    env = {
        **os.environ,
        "TSUGITE_DEMO": "1",
        "DATABASE_URL": "sqlite:///" + str(tmp_path / "profile.db"),
    }
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        admin, user = (browser.new_page(viewport={"width": 1440, "height": 960}) for _ in range(2))
        with browser_evidence(request.node, "member-profile", admin, user) as capture:
            admin.goto(url)
            admin.get_by_role("button", name="管理者", exact=True).click()
            menu(admin, "ユーザー管理")
            admin.get_by_role("link", name="ユーザーを追加", exact=True).click()
            username = admin.get_by_label("ユーザー名（メールアドレス）（必須）", exact=True)
            expect(username).to_have_js_property("required", True)
            username.fill(email)
            admin.get_by_role("button", name="追加する", exact=True).click()
            full_name = admin.get_by_label("氏名（必須）", exact=True)
            expect(full_name).to_be_focused()
            assert full_name.evaluate("field => field.validity.valueMissing")
            full_name.fill("高橋 美咲")
            admin.get_by_label("所属プロジェクト").select_option("finance")
            admin.get_by_role("button", name="追加する", exact=True).click()
            row = admin.get_by_role("row").filter(has_text=email)
            expect(row.get_by_role("rowheader")).to_have_text(email)
            expect(row.get_by_role("cell").first).to_have_text("高橋 美咲")

            authorization = headers(api, "admin")
            subject = next(
                item["subject"]
                for item in api.get("/api/members", headers=authorization)
                .raise_for_status()
                .json()["items"]
                if item["email"] == email
            )
            department = "accounting"
            api.put(
                f"/api/workspace/units/{department}",
                headers=authorization,
                json={"name": "経理部", "kind": "department"},
            ).raise_for_status()
            api.put(
                "/api/workspace/memberships",
                headers=authorization,
                json={"subject": subject, "unit_id": department},
            ).raise_for_status()

            user.goto(url)
            user.get_by_text("追加したユーザーでログイン", exact=True).click()
            user.get_by_label("登録メールアドレス").fill(email)
            user.get_by_role("button", name="このユーザーでログイン").click()
            menu(user, "自分のプロフィール")
            expect(user.get_by_label("氏名（必須）")).to_have_value("高橋 美咲")
            user.get_by_label("表示名（任意）").fill("みさき")
            user.get_by_role("button", name="保存する", exact=True).click()
            expect(user.get_by_text("プロフィールを保存しました", exact=True)).to_be_visible()
            display = user.get_by_label("表示名（任意）")
            display.fill("編集中の表示名")
            capture(user, "dismissible-notice", "保存結果と右端の閉じるボタン")
            user.get_by_role("button", name="メッセージを閉じる").press("Enter")
            expect(user.locator(".notice")).to_have_count(0)
            expect(display).to_have_value("編集中の表示名")
            for label, key in (("プロジェクト", "finance"), ("部署", department)):
                menu(admin, label)
                admin.locator(f'a[href$="/detail/{key}"]').click()
                member = (
                    admin.get_by_role("table", name="直接の所属メンバー")
                    .get_by_role("row")
                    .filter(has_text=email)
                )
                expect(member.get_by_role("cell").nth(0)).to_have_text(email)
                expect(member.get_by_role("cell").nth(1).get_by_text("高橋 美咲")).to_be_visible()
                expect(member.get_by_role("cell").nth(1)).to_contain_text("表示名　みさき")
                expect(member.get_by_role("cell").nth(2)).to_have_text(email)
            capture(admin, "directory-names", "兼務先でメールアドレスと氏名・表示名を確認")

            menu(admin, "ユーザー管理")
            row.get_by_role("button", name="プロフィールを編集").click()
            display_name = admin.get_by_label("表示名（任意）", exact=True)
            expect(display_name).to_have_value("みさき")
            display_name.press("ControlOrMeta+a")
            display_name.press("Backspace")
            expect(display_name).to_have_value("")
            with admin.expect_response(
                lambda r: (
                    r.request.method == "PATCH" and r.url.endswith(f"/api/members/{subject}/profile")
                )
            ) as edited:
                admin.get_by_role("button", name="保存する", exact=True).click()
            saved = edited.value
            assert saved.ok and saved.json()["display_name"] is None and saved.json()["revision"] == 3
            expect(admin.get_by_text("プロフィールを保存しました", exact=True)).to_be_visible()
            menu(admin, "業務操作履歴")
            admin.locator("summary").filter(has_text="検索条件").click()
            admin.get_by_label("リクエストID", exact=True).fill(saved.headers["x-request-id"])
            admin.get_by_label("操作", exact=True).select_option("profile.admin_update")
            admin.get_by_role("button", name="絞り込む").click()
            entry = admin.get_by_role("row").filter(has_text="管理者によるプロフィール変更")
            expect(entry.get_by_text(f"対象利用者 {subject}")).to_be_visible()
        browser.close()


def test_member_directory_retry_keeps_search_and_invitation(portal_session: PortalSession) -> None:
    """管理者は名簿の一時障害後に同じ条件で一覧を読み直し、同じ内容で一度だけ招待できる。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    prefix = "directory-retry-"
    existing, invitee = (f"{prefix}{name}@example.test" for name in ("existing", "new"))
    payload = {"email": invitee, "full_name": "試験 太郎", "project": "finance"}
    api.post("/api/members", headers=admin, json={**payload, "email": existing}).raise_for_status()
    open_portal(api, page, "管理者")
    open_guide_action(page, "ユーザーを招待してログインできるようにする", "ユーザー管理")
    table = page.get_by_role("table", name="登録ユーザー")
    search = page.get_by_label("ユーザー名の前方一致")
    expect(search).to_be_visible()
    query = "**/api/members?*"
    unavailable = "外部名簿を一時的に確認できません"
    page.route(query, lambda route: route.fulfill(status=503, json={"detail": unavailable}), times=1)
    search.fill(prefix)
    with page.expect_response(lambda res: urlsplit(res.url).path == "/api/members") as failed_list:
        page.get_by_role("button", name="検索", exact=True).click()
    assert failed_list.value.status == 503
    expect(page.get_by_role("alert").filter(has_text=unavailable)).to_be_visible()
    expect(search).to_have_value(prefix)

    with page.expect_response(lambda res: urlsplit(res.url).path == "/api/members") as retried_list:
        page.get_by_role("button", name="検索", exact=True).click()
    assert retried_list.value.ok
    assert urlsplit(failed_list.value.url).query == urlsplit(retried_list.value.url).query
    assert parse_qs(urlsplit(retried_list.value.url).query)["prefix"] == [prefix]
    expect(table.get_by_role("rowheader")).to_have_text([existing])
    expect(page.get_by_role("alert").filter(has_text=unavailable)).to_have_count(0)

    page.get_by_role("link", name="ユーザーを追加", exact=True).click()
    email = page.get_by_label("ユーザー名（メールアドレス）（必須）", exact=True)
    full_name = page.get_by_label("氏名（必須）", exact=True)
    project = page.get_by_label("所属プロジェクト")
    submit = page.get_by_role("button", name="追加する", exact=True)
    email.fill(invitee)
    full_name.fill(payload["full_name"])
    project.select_option("finance")
    page.route(
        "**/api/members",
        lambda route: route.fulfill(status=503, json={"detail": unavailable}),
        times=1,
    )
    with page.expect_response(
        lambda res: urlsplit(res.url).path == "/api/members" and res.request.method == "POST"
    ) as failed_invite:
        submit.click()
    assert failed_invite.value.status == 503
    expect(page.get_by_role("alert").filter(has_text=unavailable)).to_be_visible()
    assert (email.input_value(), full_name.input_value(), project.input_value()) == (
        invitee,
        payload["full_name"],
        "finance",
    ), "[directory-retry-keeps-invitation] 再試行に必要な入力が失われています"
    expect(page.get_by_text("ユーザーを追加しました", exact=True)).to_have_count(0)

    def registered_emails() -> set[str]:
        return {
            row["email"]
            for row in api.get("/api/members", headers=admin, params={"prefix": prefix})
            .raise_for_status()
            .json()["items"]
        }

    assert registered_emails() == {existing}
    with page.expect_response(
        lambda res: urlsplit(res.url).path == "/api/members" and res.request.method == "POST"
    ) as retried_invite:
        submit.click()
    assert retried_invite.value.status == 201
    assert failed_invite.value.request.post_data_json == retried_invite.value.request.post_data_json
    expect(page.get_by_text("ユーザーを追加しました", exact=True)).to_be_visible()
    row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=invitee, exact=True))
    expect(row).to_have_count(1)
    expect(row).to_contain_text(payload["full_name"])
    expect(row).to_contain_text("finance")
    assert registered_emails() == {existing, invitee}
    capture(page, "directory-retry", "一時障害後の再送で同じ利用者を一度だけ招待した一覧")


def test_invite_email_and_profile_edits(portal_session: PortalSession) -> None:
    """招待のメールアドレスとプロフィールの氏名は必須で、本人・管理者の更新を読み戻せる。"""
    from playwright.sync_api import Page

    api, admin_page, capture = portal_session
    admin = headers(api, "admin")
    address, name = "profile-edits@example.test", "合成 初期"
    invited = (
        api.post(
            "/api/members",
            headers=admin,
            json={"email": address, "full_name": name, "project": "finance"},
        )
        .raise_for_status()
        .json()
    )
    actor = headers(api, address)
    owner_endpoint = "/api/me/profile"
    admin_endpoint = "/api/members/" + invited["subject"] + "/profile"

    def stored() -> dict[str, str | int | None]:
        return api.get(owner_endpoint, headers=actor).raise_for_status().json()

    def save(page: Page, endpoint: str) -> None:
        with page.expect_response(
            lambda r: r.request.method == "PATCH" and urlsplit(r.url).path == endpoint
        ) as result:
            page.get_by_role("button", name="保存する", exact=True).click()
        assert result.value.ok
        expect(page.get_by_text("プロフィールを保存しました", exact=True)).to_be_visible()

    initial = stored()
    open_portal(api, admin_page, "管理者")
    open_guide_action(admin_page, "ユーザーを招待してログインできるようにする", "ユーザー管理")
    admin_page.get_by_role("link", name="ユーザーを追加", exact=True).click()
    invite_name = admin_page.get_by_label("氏名（必須）", exact=True)
    invite_name.fill("メール未入力の利用者")
    email = admin_page.locator("#member-email")
    invited_writes: list[str] = []
    admin_page.on(
        "request",
        lambda request: (
            invited_writes.append(request.url)
            if request.method == "POST" and urlsplit(request.url).path == "/api/members"
            else None
        ),
    )
    admin_page.get_by_role("button", name="追加する", exact=True).click()
    assert email.evaluate("input => input.validity.valueMissing"), (
        "[profile-invite-email-required] メールアドレス未入力で招待を送れます"
    )
    expect(email).to_be_focused()
    expect(invite_name).to_have_value("メール未入力の利用者")
    assert not invited_writes
    admin_page.get_by_role("link", name="キャンセル").click()

    browser = admin_page.context.browser
    assert browser is not None
    user = browser.new_page()
    try:
        user.goto(str(api.base_url))
        user.get_by_text("追加したユーザーでログイン", exact=True).click()
        user.get_by_label("登録メールアドレス").fill(address)
        user.get_by_role("button", name="このユーザーでログイン").click()
        menu(user, "自分のプロフィール")
        full_name = user.get_by_label("氏名（必須）", exact=True)
        display = user.get_by_label("表示名（任意）", exact=True)
        full_name.fill("")
        display.fill("変更を保持する表示名")
        user.get_by_role("button", name="保存する", exact=True).click()
        expect(user.get_by_role("alert").filter(has_text="氏名を入力してください")).to_be_visible()
        expect(display).to_have_value("変更を保持する表示名")
        assert stored() == initial

        full_name.fill("合成 本人更新")
        display.fill("本人の表示名")
        save(user, owner_endpoint)
        mine = stored()
        assert (mine["full_name"], mine["display_name"], mine["email"]) == (
            "合成 本人更新",
            "本人の表示名",
            address,
        )
        row = admin_page.get_by_role("row").filter(
            has=admin_page.get_by_role("rowheader", name=address, exact=True)
        )
        name_cell = row.locator('td[data-label="氏名"]')
        admin_page.reload()
        expect(name_cell).to_contain_text("本人の表示名")
        display.fill("")
        save(user, owner_endpoint)
        cleared = stored()
        assert cleared["display_name"] is None, (
            "[profile-own-display-clear] 表示名の空欄が保存されません"
        )
        assert cleared["full_name"] == "合成 本人更新"
        expect(display).to_have_value("")

        admin_page.reload()
        expect(name_cell).to_have_text("合成 本人更新")
        row.get_by_role("button", name="プロフィールを編集", exact=True).click()
        admin_name = admin_page.get_by_label("氏名（必須）", exact=True)
        admin_display = admin_page.get_by_label("表示名（任意）", exact=True)
        expect(admin_name).to_have_value("合成 本人更新")
        expect(admin_display).to_have_value("")
        admin_name.fill("合成 管理者更新")
        admin_display.fill("管理者が設定した表示名")
        save(admin_page, admin_endpoint)
        user.get_by_role("button", name="再読み込み", exact=True).click()
        expect(full_name).to_have_value("合成 管理者更新")
        expect(display).to_have_value("管理者が設定した表示名")
        latest = stored()
        assert (latest["full_name"], latest["display_name"], latest["email"]) == (
            "合成 管理者更新",
            "管理者が設定した表示名",
            address,
        )
        capture(user, "profile-edits", "管理者の編集結果を読み直した本人のプロフィール")
    finally:
        user.close()


def test_profile_preview_keeps_edits(portal_session: PortalSession) -> None:
    """本人の名前のプレビューは幅と明暗に追従し、氏名のエラーから修正して保存できる。"""
    api, page, capture = portal_session
    open_portal(api, page, "利用チーム")
    menu(page, "自分のプロフィール")
    name = page.get_by_label("氏名（必須）", exact=True)
    display = page.get_by_label("表示名（任意）", exact=True)
    preview = page.get_by_role("region", name="プロフィールのプレビュー")
    save = page.get_by_role("button", name="保存する", exact=True)
    name.fill("山田 光")
    display.fill("窓口担当")
    expect(display).to_be_focused()
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 844})
        for mode in ("light", "dark"):
            page.get_by_label("表示モード").select_option(mode)
            expect(page.locator("html")).to_have_attribute("data-mode", mode)
            expect(name).to_have_value("山田 光")
            expect(display).to_have_value("窓口担当")
            expect(preview.get_by_text("山田 光", exact=True)).to_be_visible()
            expect(preview.get_by_text("窓口担当", exact=True)).to_be_visible()
            field, panel = display.bounding_box(), preview.bounding_box()
            assert field and panel
            if width == 390:
                assert panel["y"] >= field["y"] + field["height"]
            else:
                assert panel["x"] >= field["x"] + field["width"]
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(preview.locator("#profile-initial")).to_have_text("窓")
    page.get_by_role("button", name="所属・役割", exact=True).press("Enter")
    expect(page.get_by_role("table", name="利用者のメタデータ")).to_be_visible()
    page.get_by_role("button", name="基本情報", exact=True).press("Enter")
    expect(display).to_have_value("窓口担当")
    capture(page, "profile-preview", "保存前に氏名と表示名を確認する")
    name.fill("　")
    save.click()
    expect(name).to_be_focused()
    expect(name).to_have_attribute("aria-invalid", "true")
    expect(name).to_have_attribute("aria-describedby", "profile-full-name-error")
    expect(page.locator("#profile-full-name-error")).to_have_text("氏名を入力してください")
    expect(display).to_have_value("窓口担当")
    expect(preview.get_by_text("未入力", exact=True)).to_be_visible()
    expect(preview.get_by_text("窓口担当", exact=True)).to_be_visible()
    capture(page, "profile-name-error", "氏名の修正箇所と入力を保持した表示名")
    name.fill("山田 光")
    expect(page.locator("#profile-full-name-error")).to_have_count(0)
    save.click()
    expect(page.get_by_text("プロフィールを保存しました", exact=True)).to_be_visible()
    expect(save).to_be_focused()
    display.fill("入力中")
    page.get_by_role("button", name="メッセージを閉じる").press("Enter")
    expect(page.get_by_role("heading", name="自分のプロフィール", exact=True)).to_be_focused()
    expect(display).to_have_value("入力中")
    expect(preview.get_by_text("入力中", exact=True)).to_be_visible()


VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で管理者が所属を指定してユーザーを招待する。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で管理者が所属を指定してユーザーを招待する。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で管理者が所属を指定してユーザーを招待する。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で管理者が所属を指定してユーザーを招待する。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で管理者が所属を指定してユーザーを招待する。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で管理者が所属を指定してユーザーを招待する。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_admin_invites_member_from_directory(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """登録ユーザー一覧の追加入口から、メール・氏名・所属を指定した招待を一件だけ行う。"""
    api, page, _ = portal_session
    admin = headers(api, "admin")
    address, name = "directory-invite@example.test", "合成 在庫担当"
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    members = page.locator(".home-groups").get_by_role("link", name="ユーザー管理", exact=True)
    video_detail("members-start", members)
    members.press("Enter")
    table = page.get_by_role("table", name="登録ユーザー", exact=True)
    add = page.get_by_role("link", name="ユーザーを追加", exact=True)
    expect(table.get_by_role("rowheader", name="provider", exact=True)).to_be_visible()
    expect(add).to_have_attribute("href", "#/members/create")
    capture_scene(request.node, page, 451, 0, "admin", add)
    capture_image(
        request.node,
        f"member-invite/{width}-{theme}",
        page,
        "directory-invite-entry",
        "管理者の登録ユーザー一覧と追加の入口",
    )
    add.click()

    email = page.get_by_label("ユーザー名（メールアドレス）（必須）", exact=True)
    full_name = page.get_by_label("氏名（必須）", exact=True)
    affiliation = page.get_by_label("所属プロジェクト", exact=True)
    email.fill(address)
    full_name.fill(name)
    affiliation.select_option("finance")
    expect(email).to_have_value(address)
    expect(full_name).to_have_value(name)
    expect(affiliation).to_have_value("finance")
    capture_scene(request.node, page, 451, 3, "admin", full_name)
    capture_image(
        request.node,
        f"member-invite/{width}-{theme}",
        page,
        "directory-invite-fields",
        "合成の連絡先と氏名および所属を指定した追加フォーム",
    )

    def matching() -> list[dict[str, object]]:
        data = (
            api.get("/api/members", headers=admin, params={"prefix": address}).raise_for_status().json()
        )
        return [row for row in data["items"] if row["email"] == address]

    assert matching() == []
    video_detail("member-2", page.get_by_role("button", name="追加する", exact=True))
    with page.expect_response(
        lambda response: (
            response.request.method == "POST" and urlsplit(response.url).path == "/api/members"
        )
    ) as saved:
        page.get_by_role("button", name="追加する", exact=True).press("Enter")
    assert saved.value.status == 201
    invited_subject = saved.value.json()["subject"]
    assert saved.value.request.post_data_json == {
        "email": address,
        "full_name": name,
        "project": "finance",
        "display_name": None,
    }
    expect(page.get_by_text("ユーザーを追加しました", exact=True)).to_be_visible()
    video_detail("invited", page.get_by_text("ユーザーを追加しました", exact=True))
    page.reload()
    expect(table).to_be_visible(timeout=30_000)
    row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=address, exact=True))
    expect(row).to_have_count(1)
    expect(row).to_contain_text(name)
    expect(row).to_contain_text("finance")
    expect(table.get_by_role("rowheader", name="provider", exact=True)).to_have_count(1)
    committed = matching()
    assert len(committed) == 1 and committed[0]["subject"] == invited_subject
    assert committed[0]["full_name"] == name and not committed[0]["admin"]
    expect(row.get_by_role("cell", name="なし", exact=True)).to_be_visible()
    video_detail("member-3", row)


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_consumer_profile_display_and_completion_scenes(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """本人の表示名入力から切替・保存・通知閉じ・同じ値の再読込までを照合する。"""
    api, page, _ = portal_session
    actor = headers(api, "consumer")
    endpoint = "/api/me/profile"
    original = api.get(endpoint, headers=actor).raise_for_status().json()
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "利用チーム")
    start = "dark" if theme == "light" else "light"
    mode = page.get_by_label("表示モード", exact=True)
    mode.select_option(start)
    menu(page, "自分のプロフィール")
    profile = page.get_by_role("heading", name="自分のプロフィール", exact=True)
    preview = page.get_by_role("region", name="プロフィールのプレビュー")
    full_name = page.get_by_label("氏名（必須）", exact=True)
    display = page.get_by_label("表示名（任意）", exact=True)
    save = page.get_by_role("button", name="保存する", exact=True)
    expect(profile).to_be_visible()
    expect(full_name).to_have_value(original["full_name"] or "")
    expect(display).to_have_value(original["display_name"] or "")
    expect(preview).to_be_visible()
    mode.select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    capture_scene(request.node, page, 435, 11, "consumer", display)

    mode.select_option(start)
    temporary = "合成 倉庫改善の担当"
    name = original["full_name"] or "合成 利用者"
    full_name.fill(name)
    display.fill(temporary)
    expect(preview.get_by_text(temporary, exact=True)).to_be_visible()
    mode.select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    expect(display).to_have_value(temporary)
    expect(full_name).to_have_value(name)
    expect(preview.get_by_text(temporary, exact=True)).to_be_visible()
    assert api.get(endpoint, headers=actor).raise_for_status().json() == original
    capture_scene(request.node, page, 435, 15, "consumer", display)

    writes: list[dict[str, object]] = []

    def record(out: Request) -> None:
        if out.method == "PATCH" and urlsplit(out.url).path == endpoint:
            writes.append(out.post_data_json)

    page.on("request", record)
    with page.expect_response(
        lambda response: response.request.method == "PATCH" and urlsplit(response.url).path == endpoint
    ) as saved:
        save.press("Enter")
    assert saved.value.ok
    notice = page.get_by_text("プロフィールを保存しました", exact=True)
    close = page.get_by_role("button", name="メッセージを閉じる", exact=True)
    expect(notice).to_be_visible()
    expect(close).to_be_visible()
    expect(display).to_have_value(temporary)
    capture_scene(request.node, page, 435, 19, "consumer", close)
    close.press("Enter")
    expect(notice).to_have_count(0)
    expect(profile).to_be_focused()
    expect(display).to_have_value(temporary)
    expect(preview.get_by_text(temporary, exact=True)).to_be_visible()

    page.reload()
    expect(display).to_have_value(temporary)
    expect(preview.get_by_text(temporary, exact=True)).to_be_visible()
    expect(notice).to_have_count(0)
    assert len(writes) == 1 and writes[0]["display_name"] == temporary
    stored = api.get(endpoint, headers=actor).raise_for_status().json()
    assert stored["display_name"] == temporary and stored["full_name"] == name
    assert stored["email"] == original["email"] and stored["revision"] == original["revision"] + 1
    capture_scene(request.node, page, 435, 22, "consumer", preview.get_by_text(temporary, exact=True))
    capture_image(
        request.node,
        f"chapter01/{width}-{theme}",
        page,
        "profile-display-complete",
        "通知を閉じ再読込した後も本人の表示名を確かめる",
    )
