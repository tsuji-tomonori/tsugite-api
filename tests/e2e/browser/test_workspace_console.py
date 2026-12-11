"""ポータルの画面で、管理者による組織階層と兼務の設定、リーダーによるキー管理・利用状況の確認・停止と再開を検証する。"""

import os
import re
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page, expect, sync_playwright

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import approved, headers, invocation_headers
from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.guide_pages import guide_page
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image

__all__ = ["portal_session"]


def menu(page: Page, label: str | re.Pattern[str]) -> None:
    navigate(page, label if isinstance(label, str) else label.pattern)


def open_form(page: Page, summary: str) -> None:
    label = page.locator("summary").filter(has_text=re.compile("^" + re.escape(summary) + "$"))
    # A retained PuePy details element can remain open after a successful submit.
    host = label.locator("..")
    if host.get_attribute("open") is None:
        label.click()


def test_workspace_key_console(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """管理者が組織階層と兼務を設定し、リーダーがキー・利用状況・停止と再開を操作する"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "org.db")}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        owner, user = (headers(api, r) for r in ("provider", "consumer"))
        asset, _, path = approved(api, owner, user)
        email = "finance.member.with.a.long.address@example.test"
        api.post(
            "/api/members",
            headers=headers(api, "admin"),
            json={"full_name": "試験 花子", "email": email, "project": "finance", "role": "consumer"},
        ).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        admin, leader = (browser.new_page(viewport={"width": 1440, "height": 960}) for _ in range(2))
        for page in (admin, leader):
            page.on("dialog", lambda dialog: dialog.accept())
        with browser_evidence(request.node, "workspace", admin, leader) as capture:
            admin.goto(url)
            admin.get_by_role("button", name="管理者", exact=True).click()
            expect(admin.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
            for name, identifier, parent, kind in (
                ("事業本部", "business", "", "department"),
                ("経理部", "accounts", "business", "department"),
                ("決算チーム", "closing", "accounts", "department"),
                ("会計分析", "accounting-data", "closing", "project"),
                ("監査室", "audit-office", "", "department"),
            ):
                label = "部署" if kind == "department" else "プロジェクト"
                menu(admin, label)
                if identifier == "accounts":
                    guide_page(admin.get_by_role("link", name=label + "を作成"), "organization-1")
                admin.get_by_role("link", name=label + "を作成").click()
                admin.get_by_label("名称", exact=True).fill(name)
                admin.get_by_label("識別子", exact=True).fill(identifier)
                admin.get_by_label("親部署").select_option(parent)
                if identifier == "accounts":
                    guide_page(admin.get_by_label("名称", exact=True), "organization-2")
                admin.get_by_role("button", name="保存", exact=True).click()
                expect(admin.get_by_role("heading", name=re.compile(name + "$"))).to_be_visible()

            admin.get_by_role("link", name="部署を編集").click()
            expect(admin.get_by_role("heading", name="部署の編集")).to_be_visible()
            admin.set_viewport_size({"width": 390, "height": 844})
            save = admin.get_by_role("button", name="保存", exact=True)
            expect(save).to_have_css("min-height", "48px")
            expect(save).to_have_css("padding-left", "24px")
            expect(save.locator("..")).to_have_css("gap", "16px")
            assert admin.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            capture(admin, "edit-mobile", "スマートフォン幅で対象の部署と保存・キャンセルの間隔を確認")
            admin.set_viewport_size({"width": 1440, "height": 960})
            admin.get_by_label("名称", exact=True).fill("内部監査室")
            admin.get_by_role("button", name="保存", exact=True).click()
            expect(admin.get_by_role("heading", name="内部監査室")).to_be_visible()
            for unit, title in (("business", "本部長"), ("audit-office", "兼務"), ("finance", "課長")):
                menu(admin, "プロジェクト" if unit == "finance" else "部署")
                admin.locator(f'a[href$="/detail/{unit}"]').click()
                members = admin.get_by_role("table", name="直接の所属メンバー")
                membership = members.get_by_role("row").filter(has_text="consumer")
                if unit == "finance":
                    invited = members.get_by_role("row").filter(has_text=email)
                    for role, label in (("link", "所属を編集"), ("button", "所属を解除")):
                        existing_action = membership.get_by_role(role, name=label).bounding_box()
                        invited_action = invited.get_by_role(role, name=label).bounding_box()
                        assert existing_action and invited_action
                        assert existing_action["x"] == invited_action["x"]
                    capture(
                        admin,
                        "direct-members",
                        "氏名とメールアドレスの長さが違う行で、所属の操作位置を確認",
                    )
                    admin.set_viewport_size({"width": 390, "height": 844})
                    assert admin.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    with admin.expect_response(
                        lambda r: "/workspace/memberships?" in r.url and r.request.method == "DELETE"
                    ) as removed:
                        invited.get_by_role("button", name="所属を解除").click()
                    assert removed.value.ok
                    expect(invited).to_have_count(0)
                    admin.set_viewport_size({"width": 1440, "height": 960})
                    membership.get_by_role("link", name="所属を編集").click()
                else:
                    admin.get_by_role("link", name="メンバーを追加").click()
                    if unit == "business":
                        guide_page(admin.get_by_label("ユーザー", exact=True), "organization-3")
                    admin.get_by_label("ユーザー", exact=True).select_option("consumer")
                admin.get_by_label("役職", exact=True).fill(title)
                if unit == "business":
                    guide_page(admin.get_by_label("役職", exact=True), "organization-4")
                admin.get_by_label("管理権限").select_option("yes")
                with admin.expect_response(
                    lambda r: r.url.endswith("/workspace/memberships") and r.request.method == "PUT"
                ) as saved:
                    admin.get_by_role("button", name="所属を保存").click()
                assert saved.value.ok
                expect(membership.get_by_text("リーダー")).to_be_visible()
                expect(membership.get_by_text(title)).to_be_visible()
                expect(admin.get_by_text("所属と役職を保存しました")).to_be_visible()

            menu(admin, "プロジェクト")
            admin.get_by_role("link", name="会計分析", exact=True).click()
            tree_end = admin.get_by_role("heading", name="事業本部 / 経理部 / 決算チーム / 会計分析")
            tree_end.scroll_into_view_if_needed()
            capture(admin, "hierarchy", "事業本部・経理部・決算チームの下に新規プロジェクトを配置")
            leader.goto(url)
            leader.get_by_role("button", name="利用チーム", exact=True).click()
            expect(leader.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
            for name, kind, scopes in (
                ("在庫試験用", "personal", [asset]),
                ("経理共有", "shared", []),
            ):
                api.post(
                    "/api/keys",
                    headers=user,
                    json={"name": name, "kind": kind, "project": "finance", "api_ids": scopes},
                ).raise_for_status()
            menu(leader, re.compile("APIキー"))
            table = leader.get_by_role("table", name="APIキー一覧")
            for name in ("在庫試験用", "経理共有"):
                expect(table.get_by_role("rowheader", name=name, exact=True)).to_be_visible()

            capture(leader, "keys", "同じプロジェクトの本人専用キーと共有キー。範囲と状態を確認")
            records = api.get("/api/keys", headers=user).raise_for_status().json()
            owned = next(k for k in records if k["name"] == "在庫試験用")
            assert owned["api_ids"] == [asset]
            call_headers = {**user, "X-Tsugite-Key-Id": owned["id"]}
            assert api.get(path, headers=call_headers).status_code == 200

            menu(leader, "部署")
            leader.get_by_role("link", name="事業本部", exact=True).click()
            guide_page(leader.get_by_role("link", name="モニタリング"), "suspend-1")
            leader.get_by_role("link", name="モニタリング").click()
            expect(leader.get_by_role("heading", name="部署のモニタリング")).to_be_visible()
            expect(leader.get_by_role("meter").first).to_have_attribute("value", "1")
            capture(leader, "usage", "本部リーダーがプロジェクト別・API別の利用件数を確認")
            leader.get_by_role("link", name="詳細に戻る").click()
            guide_page(leader.get_by_role("button", name="利用を停止"), "suspend-2")
            leader.get_by_role("button", name="利用を停止").click()
            expect(leader.get_by_role("button", name="利用を再開")).to_be_visible()
            menu(leader, "部署")
            child = leader.get_by_role("row").filter(
                has=leader.get_by_role("link", name="経理部", exact=True)
            )
            expect(child.get_by_text("事業本部の設定により利用停止中")).to_be_visible()
            capture(leader, "stopped", "上位部署の利用停止が配下の経理部に反映された状態")
            assert api.get(path, headers=call_headers).status_code in (403, 423)
            leader.get_by_role("link", name="事業本部", exact=True).click()
            guide_page(leader.get_by_role("button", name="利用を再開"), "suspend-3")
            leader.get_by_role("button", name="利用を再開").click()
            expect(leader.get_by_role("button", name="利用を停止")).to_be_visible()
            assert api.get(path, headers=call_headers).status_code == 200
            menu(leader, re.compile("APIキー"))
            row = leader.get_by_role("row").filter(
                has=leader.get_by_role("rowheader", name="在庫試験用")
            )
            row.get_by_role("button", name="キーを失効").click()
            expect(row.get_by_text(re.compile("失効済み"))).to_be_visible()
            assert api.get(path, headers=call_headers).status_code in (401, 403)

            for i in range(11):
                api.put(
                    f"/api/workspace/units/page-check-{i}",
                    headers=headers(api, "admin"),
                    json={"kind": "department", "name": f"一覧確認{i:02}"},
                ).raise_for_status()
            menu(admin, "部署")
            directory = admin.get_by_role("table", name="部署一覧")
            names = directory.locator("tbody th a")
            expect(names).to_have_count(10)
            first_page = names.all_text_contents()
            capture(admin, "directory", "部署一覧に10件とページ移動を表示")
            admin.get_by_role("link", name="次へ", exact=True).click()
            expect(admin).to_have_url(re.compile(r"#/departments/page/2$"))
            expect(admin.get_by_role("link", name="前へ")).to_be_visible()
            second_page = names.all_text_contents()
            assert second_page and set(first_page).isdisjoint(second_page)
            admin.go_back()
            expect(names).to_have_count(10)
            assert names.all_text_contents() == first_page
        browser.close()


def test_consumer_project_directory(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """finance の利用者には所属先が1件だけ表示され、未所属の詳細URLを開いても情報は表示されない"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "org.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.goto(url)
        page.get_by_role("button", name="利用チーム", exact=True).click()
        expect(page.get_by_role("heading", name="ホーム", exact=True)).to_be_visible()
        menu(page, "プロジェクト")
        projects = page.get_by_role("table", name="プロジェクト一覧")
        expect(projects.locator("tbody tr")).to_have_count(1)
        own = projects.get_by_role("link", name="finance", exact=True)
        expect(own).to_be_visible()
        capture_image(
            request.node, "workspace", page, "own-projects", "finance だけに所属する利用者の一覧"
        )
        own.click()
        expect(page.get_by_role("heading", name="finance", exact=True)).to_be_visible()
        page.goto(url + "/#/projects/detail/supply")
        expect(page.get_by_text("対象が見つかりません。", exact=True)).to_be_visible()
        expect(page.get_by_role("heading", name="supply", exact=True)).to_have_count(0)
        browser.close()


def test_retire_workspace_units(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """管理画面で部署を移管して子部署を引き継ぎ、未使用の子部署を削除できる。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "retire.db")}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        admin = headers(api, "admin")
        for key, parent in (("old", ""), ("new", ""), ("child", "old")):
            api.put(
                "/api/workspace/units/" + key,
                headers=admin,
                json={"name": key, "kind": "department", "parent": parent},
            ).raise_for_status()
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page()
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(url)
        page.get_by_role("button", name="管理者", exact=True).click()
        menu(page, "部署")
        page.get_by_role("link", name="old", exact=True).click()
        open_form(page, "移管・削除")
        page.get_by_label("移管先", exact=True).select_option("new")
        page.get_by_role("button", name="部署を移管", exact=True).click()
        expect(page.get_by_role("heading", name="new", exact=True)).to_be_visible()
        menu(page, "部署")
        page.get_by_role("link", name="child", exact=True).click()
        expect(page.get_by_role("heading", name="new / child", exact=True)).to_be_visible()
        capture_image(
            request.node, "workspace", page, "transferred", "移管先 new の配下にある子部署 child"
        )
        open_form(page, "移管・削除")
        page.get_by_role("button", name="部署を削除", exact=True).click()
        expect(page.get_by_role("table", name="部署一覧")).to_be_visible()
        expect(page.get_by_role("link", name="child", exact=True)).to_have_count(0)
        expect(page.get_by_role("link", name="new", exact=True)).to_be_visible()
        capture_image(request.node, "workspace", page, "retired", "child の削除後、new が残った部署一覧")
        browser.close()


def test_department_directory_layout(tmp_path: Path, request: pytest.FixtureRequest) -> None:
    """狭幅・中幅・広幅で部署の件数と作成操作が表の左右に揃い、説明と表から間隔が空く。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "layout.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        admin = browser.new_page()
        token = admin.request.post(url + "/api/demo/admin").json()["access_token"]
        created = admin.request.put(
            url + "/api/workspace/units/planning",
            headers={"Authorization": "Bearer " + token},
            data={"kind": "department", "name": "企画部"},
        )
        assert created.ok
        admin.goto(url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        menu(admin, "部署")
        expect(admin.get_by_role("link", name="企画部", exact=True)).to_be_visible()
        for width in (320, 768, 1440):
            admin.set_viewport_size({"width": width, "height": 960})
            expect(admin.locator("#workspace")).to_have_attribute(
                "data-nav", "closed" if width <= 780 else "open"
            )
            toolbar = admin.locator(".directory-toolbar")
            expect(toolbar.get_by_role("link", name="部署を作成", exact=True)).to_be_visible()
            expect(toolbar.get_by_text(re.compile(r"^全 \d+ 件$"))).to_be_visible()
            # リサイズに伴うスクロール位置の変化が座標に混ざらないよう、同じフレームで測る。
            bounds = toolbar.evaluate("""async bar => {
                await document.fonts.ready;
                await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
                const rect = element => element.getBoundingClientRect().toJSON();
                const content = bar.closest('.content');
                return {
                    create: rect(bar.querySelector('a')),
                    count: rect(bar.querySelector('strong')),
                    description: rect(content.querySelector('.directory-description')),
                    region: rect(content.querySelector('[role="region"][aria-label="部署一覧"]')),
                    overflow: document.documentElement.scrollWidth - innerWidth,
                };
            }""")
            create, count = bounds["create"], bounds["count"]
            region = bounds["region"]
            assert create["top"] - bounds["description"]["bottom"] >= 16, (width, bounds)
            assert create["left"] - count["right"] >= 16, (width, bounds)
            assert abs(count["left"] - region["left"]) <= 1, (width, bounds)
            assert abs(create["right"] - region["right"]) <= 1, (width, bounds)
            assert region["top"] - create["bottom"] >= 16, (width, bounds)
            assert bounds["overflow"] <= 0, (width, bounds)
            capture_image(
                request.node, "workspace", admin, f"directory-{width}", f"部署一覧・幅{width}px"
            )
        browser.close()


def test_project_roster_and_monitoring(portal_session: PortalSession) -> None:
    """直接名簿は本人・役割・操作を別の列に表示し、モニタリングは選択プロジェクトの件数と役職を表示する。"""
    api, page, capture = portal_session
    owner, user, admin = (headers(api, name) for name in ("provider", "consumer", "admin"))
    _, _, path = approved(api, owner, user)
    assert api.get(path, headers=invocation_headers(api, user)).raise_for_status().status_code == 200
    email, name, title = "inventory.qa@example.test", "井上 直美", "試験記録担当"
    person = (
        api.post(
            "/api/members",
            headers=admin,
            json={"email": email, "full_name": name, "project": "finance", "role": "consumer"},
        )
        .raise_for_status()
        .json()
    )
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance", "subject": person["subject"], "title": title, "leader": True},
    ).raise_for_status()

    open_portal(api, page, "管理者")
    navigate(page, "プロジェクト")
    page.locator('a[href="#/projects/detail/finance"]').click()
    detail = page.get_by_role("table", name="直接の所属メンバー")
    expect(detail.get_by_role("columnheader")).to_have_text(
        ["ユーザー名", "氏名", "メールアドレス", "担当ロール", "操作"]
    )
    record = detail.get_by_role("row").filter(has_text=name)
    cells = record.get_by_role("cell")
    expect(cells.nth(1)).to_contain_text(name)
    expect(cells.nth(2)).to_have_text(email)
    expect(cells.nth(3)).to_contain_text("リーダー")
    expect(cells.nth(3)).to_contain_text(title)
    expect(cells.nth(4).get_by_role("link", name="所属を編集")).to_be_visible()
    expect(cells.nth(4).get_by_role("button", name="所属を解除")).to_be_visible()
    capture(page, "project-roster-columns", "氏名・メールアドレス・担当ロール・管理操作を列ごとに確認")

    with page.expect_response(
        lambda res: res.url.endswith("/workspace/units/finance/usage")
    ) as monitored:
        page.get_by_role("link", name="モニタリング", exact=True).click()
    assert monitored.value.ok
    usage = monitored.value.json()
    assert usage["unit_id"] == "finance" and usage["calls"] == 1
    expect(
        page.get_by_text("選択したプロジェクトの利用実績を集計しています。", exact=True)
    ).to_be_visible()
    expect(page.get_by_role("meter").first).to_have_attribute("value", "1")
    page.locator("summary").filter(has_text=re.compile(r"^所属メンバー（")).click()
    roster = page.get_by_role("table", name="所属メンバー一覧")
    expect(roster.get_by_role("columnheader")).to_have_text(
        ["ユーザー名", "氏名", "所属", "役職", "管理権限"]
    )
    shown = roster.get_by_role("row").filter(has_text=name)
    expect(shown.get_by_role("cell").nth(2)).to_have_text(title)
    expect(shown.get_by_role("cell").nth(3), "[monitor-project-member-leader]").to_have_text("リーダー")
    capture(page, "project-monitor-roster", "選択プロジェクトの実績とメンバーの役職・管理権限")
