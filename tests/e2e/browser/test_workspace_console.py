"""ポータルの画面で、管理者による組織階層と兼務の設定、リーダーによるキー管理・利用状況の確認・停止と再開を検証する。"""

import os
import re
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Page, expect, sync_playwright

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset
from tests.support.catalog_journey import browser_evidence, navigate
from tests.support.guide_pages import guide_page
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image
from tests.support.video import detail as video_detail

__all__ = ["portal_session"]


def menu(page: Page, label: str | re.Pattern[str]) -> None:
    navigate(page, label if isinstance(label, str) else label.pattern)


def open_form(page: Page, summary: str) -> None:
    if summary == "移管・削除":
        page.locator("#unit-transfer-tab, .transfer-panel > summary").first.wait_for()
    if summary == "移管・削除" and page.locator("#unit-transfer-tab").count():
        action = page.get_by_role("button", name=summary, exact=True)
        if action.get_attribute("aria-expanded") == "false":
            action.click()
        expect(action).to_have_attribute("aria-expanded", "true")
        expect(page.locator("#unit-transfer")).to_be_visible()
        return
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
            expect(save, "[workspace-edit-save-height]").to_have_css("min-height", "48px")
            expect(save, "[workspace-edit-save-padding]").to_have_css("padding-left", "24px")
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
                    add_member = admin.get_by_role("link", name="メンバーを追加", exact=True)
                    if unit == "business":
                        video_detail("open-membership", add_member)
                    add_member.click()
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
            leader.get_by_label("停止理由").fill("合成の定期保守")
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
    """狭幅・中幅・広幅で部署の件数と作成操作が表の左右に揃い、組織のタブと表から間隔が空く。"""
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
            tabs = admin.get_by_role("navigation", name="組織の表示", exact=True)
            expect(tabs.get_by_role("link")).to_have_text(["部署", "プロジェクト"])
            expect(tabs.locator('[aria-current="page"]')).to_have_text("部署")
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
                    tabs: rect(content.querySelector('.work-tabs')),
                    region: rect(content.querySelector('[role="region"][aria-label="部署一覧"]')),
                    overflow: document.documentElement.scrollWidth - innerWidth,
                };
            }""")
            create, count = bounds["create"], bounds["count"]
            region = bounds["region"]
            assert create["top"] - bounds["tabs"]["bottom"] >= 16, (width, bounds)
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


def test_unused_unit_retirement_and_blockers(portal_session: PortalSession) -> None:
    """管理者は未使用組織だけを削除でき、依存がある組織と廃止済み識別子を変更できない。"""
    api, page, capture = portal_session
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    units = "/api/workspace/units/"
    for key, name, kind, parent in (
        ("keep-parent", "配下あり", "department", ""),
        ("keep-child", "配下の子部署", "department", "keep-parent"),
        ("keep-member", "所属者あり", "department", ""),
        ("keep-right", "利用権あり", "project", ""),
        ("unused-unit", "未使用の部署", "department", ""),
        ("unused-project", "未使用のプロジェクト", "project", ""),
    ):
        api.put(
            units + key, headers=admin, json={"name": name, "kind": kind, "parent": parent}
        ).raise_for_status()
    subject = api.get("/api/me", headers=user).raise_for_status().json()["subject"]
    for unit in ("keep-member", "keep-right"):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": unit, "title": "試験担当", "leader": False},
        ).raise_for_status()
    asset = (
        api.post("/api/apis", headers=owner, json={**FORM, "slug": "organization-retirement"})
        .raise_for_status()
        .json()["id"]
    )
    product = "/api/apis/" + asset
    publish_asset(api, product, owner).raise_for_status()
    right = (
        api.post(
            product + "/requests",
            headers=user,
            json={"project": "keep-right", "environment": "sandbox", "reason": "試験用の利用申請"},
        )
        .raise_for_status()
        .json()
    )
    decision = api.post(
        "/api/requests/" + right["id"],
        headers=owner,
        json={"action": "approve", "revision": right["revision"], "reason": "試験用の判断"},
    ).raise_for_status()
    assert decision.status_code == 200 and decision.json()["status"] == "approved"

    open_portal(api, page, "管理者")

    def delete_selected(label: str, name: str, key: str) -> None:
        """プロジェクトは画面内、部署は元の標準確認で同じ対象だけを確定する。"""
        button = page.get_by_role("button", name=label + "を削除", exact=True)
        if label == "プロジェクト":
            button.click()
            dialog = page.get_by_role("dialog", name="プロジェクトの廃止を確認", exact=True)
            expect(dialog.get_by_text(f"削除対象：{name}（{key}）", exact=True)).to_be_visible()
            dialog.get_by_role("button", name="削除する", exact=True).click()
        else:
            page.once("dialog", lambda dialog: dialog.accept())
            with page.expect_event("dialog") as observed:
                button.click()
            assert observed.value.message == f"{name}（{key}）を削除しますか？"

    for label, path, key, message in (
        (
            "部署",
            "departments",
            "keep-parent",
            "配下の部署・プロジェクトがあります。移管先を選択してください",
        ),
        (
            "部署",
            "departments",
            "keep-member",
            "所属者がいます。所属を解除するか移管先を選択してください",
        ),
        (
            "プロジェクト",
            "projects",
            "finance",
            "接続設定のあるプロジェクトです。移管先を選択してください",
        ),
        (
            "プロジェクト",
            "projects",
            "keep-right",
            "利用申請・利用権があります。移管先を選択してください",
        ),
    ):
        navigate(page, label)
        page.locator(f'a[href="#/{path}/detail/{key}"]').click()
        open_form(page, "移管・削除")
        expect(
            page.get_by_text(
                "所属者や利用中の設定がない組織は削除できます。廃止した識別子は再使用できません。"
            ),
            "[unit-retirement-rule-visible]",
        ).to_be_visible()
        name = next(
            unit["name"]
            for unit in api.get("/api/workspace", headers=admin).json()["units"]
            if unit["id"] == key
        )
        with page.expect_response(
            lambda r: r.url.endswith(units + key) and r.request.method == "DELETE"
        ) as blocked:
            delete_selected(label, name, key)
        assert blocked.value.status == 409 and blocked.value.json()["detail"] == message
        expect(page.get_by_role("alert").filter(has_text=message)).to_be_visible()
        expect(page).to_have_url(re.compile(rf"#/{path}/detail/{key}$"))
    capture(page, "unit-retirement-blocked", "利用権が残るプロジェクトでは削除できず、理由が表示される")
    remaining = api.get("/api/workspace", headers=admin).raise_for_status().json()["units"]
    assert {"keep-parent", "keep-child", "keep-member", "finance", "keep-right"} <= {
        unit["id"] for unit in remaining
    }

    for label, key, screenshot in (
        ("プロジェクト", "unused-project", "unused-project-retired"),
        ("部署", "unused-unit", "unused-unit-retired"),
    ):
        name = f"未使用の{label}"
        navigate(page, label)
        page.get_by_role("link", name=name, exact=True).click()
        open_form(page, "移管・削除")
        with page.expect_response(
            lambda r: r.url.endswith(units + key) and r.request.method == "DELETE"
        ) as deleted:
            delete_selected(label, name, key)
        assert deleted.value.ok and deleted.value.json()["removed"]
        expect(
            page.get_by_role("status").filter(has_text=label + "を削除しました"),
            "[unit-retirement-confirmed]",
        ).to_be_visible()
        expect(
            page.get_by_role("table", name=label + "一覧").get_by_role("link", name=name, exact=True)
        ).to_have_count(0)
        capture(page, screenshot, f"削除した未使用の{label}が一覧から消える")

    page.get_by_role("link", name="部署を作成", exact=True).click()
    page.get_by_label("名称", exact=True).fill("以前と異なる名称")
    page.get_by_label("識別子", exact=True).fill("unused-unit")
    with page.expect_response(
        lambda r: r.url.endswith(units + "unused-unit") and r.request.method == "PUT"
    ) as reused:
        page.get_by_role("button", name="保存", exact=True).click()
    assert reused.value.status == 409
    expect(page.get_by_role("alert").filter(has_text="廃止した識別子は再使用できません")).to_be_visible()
    capture(page, "unit-identifier-rejected", "廃止済みの識別子を再入力すると保存できない")


def test_department_transfer_preserves_roles_after_conflict(portal_session: PortalSession) -> None:
    """移管が重複所属で止まっても、解消後に子部署と移管元の役職・リーダー設定を引き継ぐ。"""
    api, page, capture = portal_session
    admin, user = (headers(api, role) for role in ("admin", "consumer"))
    source, target, child = "transfer-first", "transfer-next", "transfer-child"
    for key, name, parent in (
        (source, "特別企画部", ""),
        (target, "統合企画部", ""),
        (child, "計画課", source),
    ):
        api.put(
            f"/api/workspace/units/{key}",
            headers=admin,
            json={"kind": "department", "name": name, "parent": parent},
        ).raise_for_status()
    subject = api.get("/api/me", headers=user).raise_for_status().json()["subject"]
    for unit, title, leader in ((source, "計画責任者", True), (target, "兼務担当", False)):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": unit, "title": title, "leader": leader},
        ).raise_for_status()

    def details(key):
        navigate(page, "部署")
        page.locator(f'a[href="#/departments/detail/{key}"]').click()

    def transfer():
        details(source)
        open_form(page, "移管・削除")
        page.get_by_label("移管先", exact=True).select_option(target)
        with page.expect_response(
            lambda r: (
                r.url.endswith(f"/workspace/units/{source}/transfer") and r.request.method == "POST"
            )
        ) as result:
            page.get_by_role("button", name="部署を移管", exact=True).click()
        return result.value

    open_portal(api, page, "管理者")
    confirmations = []

    def confirm(dialog):
        confirmations.append(dialog.message)
        dialog.accept()

    page.on("dialog", confirm)
    before = api.get("/api/workspace", headers=admin).raise_for_status().json()
    blocked = transfer()
    message = "移管先に同じ所属があります。重複を解消してください"
    assert blocked.status == 409 and blocked.json()["detail"] == message
    expect(page.get_by_role("alert").filter(has_text=message)).to_be_visible()
    expect(page).to_have_url(re.compile(rf"#/departments/detail/{source}$"))
    assert "特別企画部 を 統合企画部 へ移管" in confirmations[-1]
    after = api.get("/api/workspace", headers=admin).raise_for_status().json()
    assert (after["units"], after["memberships"]) == (before["units"], before["memberships"])
    capture(
        page, "transfer-conflict-preserves-both", "重複所属で移管が止まり、元の詳細と理由が表示される"
    )

    details(target)
    roster = page.get_by_role("table", name="直接の所属メンバー")
    duplicate = roster.get_by_role("row").filter(has_text="兼務担当")
    with page.expect_response(
        lambda r: "/workspace/memberships?" in r.url and r.request.method == "DELETE"
    ) as removed:
        duplicate.get_by_role("button", name="所属を解除", exact=True).click()
    assert removed.value.ok and removed.value.json()["removed"]
    expect(duplicate).to_have_count(0)
    assert "統合企画部" in confirmations[-1] and "所属を解除" in confirmations[-1]

    retried = transfer()
    assert retried.ok and retried.json()["removed"]
    expect(page.get_by_role("heading", name="統合企画部", exact=True)).to_be_visible()
    expect(
        page.get_by_role("status").filter(has_text="部署を移管しました"),
        "[department-transfer-retried]",
    ).to_be_visible()
    role = roster.get_by_role("row").filter(has_text="計画責任者").get_by_role("cell").nth(3)
    expect(role).to_contain_text("計画責任者")
    expect(
        role.get_by_text("リーダー", exact=True), "[department-transfer-keeps-leader]"
    ).to_be_visible()
    capture(page, "transferred-member-role", "移管先の名簿は移管元の役職とリーダー設定を表示する")

    details(child)
    expect(page.get_by_role("heading", name="統合企画部 / 計画課", exact=True)).to_be_visible()
    capture(page, "transferred-child-parent", "移管した子部署の親は統合企画部になる")
    navigate(page, "部署")
    expect(page.get_by_role("link", name="特別企画部", exact=True)).to_have_count(0)
    current = api.get("/api/workspace", headers=admin).raise_for_status().json()
    assert {u["id"]: u["parent"] for u in current["units"]}[child] == target
    membership = [
        (m["unit_id"], m["title"], m["leader"])
        for m in current["memberships"]
        if m["subject"] == subject and m["unit_id"] in (source, target)
    ]
    assert membership == [(target, "計画責任者", True)]


def test_membership_uses_current_directory(portal_session: PortalSession) -> None:
    """名簿に残る人だけを所属に追加し、編集中に退会した人への付与を保存しない。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    key, name = "membership-directory", "名簿の確認"
    api.put(
        f"/api/workspace/units/{key}", headers=admin, json={"kind": "department", "name": name}
    ).raise_for_status()
    people = []
    for prefix in ("current", "retiring"):
        email = f"{prefix}-directory@example.test"
        person = (
            api.post(
                "/api/members",
                headers=admin,
                json={"role": "consumer", "email": email, "project": "finance", "full_name": prefix},
            )
            .raise_for_status()
            .json()
        )
        people.append((person["subject"], email))
    (active, active_mail), (retiring, _) = people

    def editor():
        navigate(page, "部署")
        page.get_by_role("link", name=name, exact=True).click()
        page.get_by_role("link", name="メンバーを追加", exact=True).click()
        people_list = page.get_by_label("ユーザー", exact=True)
        if people_list.locator(f'option[value="{active}"]').count() == 0:
            with page.expect_response(
                lambda r: "/api/members?" in r.url and r.request.method == "GET"
            ) as loaded:
                page.get_by_role("button", name="登録ユーザーを読み込む", exact=True).click()
            assert loaded.value.ok
        expect(people_list.locator(f'option[value="{active}"]')).to_have_count(1)
        return people_list

    def save(person, title, leader="no"):
        page.get_by_label("ユーザー", exact=True).select_option(person)
        page.get_by_label("役職", exact=True).fill(title)
        page.get_by_label("管理権限", exact=True).select_option(leader)
        with page.expect_response(
            lambda r: r.url.endswith("/workspace/memberships") and r.request.method == "PUT"
        ) as saved:
            page.get_by_role("button", name="所属を保存", exact=True).click()
        return saved.value

    open_portal(api, page, "管理者")
    people_list = editor()
    expect(people_list.locator(f'option[value="{retiring}"]')).to_have_count(1)
    deleted = api.delete(f"/api/members/{retiring}", headers=admin).raise_for_status()
    assert deleted.json()["deleted"]
    rejected = save(retiring, "追加されない")
    assert rejected.status == 409 and rejected.json()["detail"] == "削除済みのユーザーです"
    expect(page.get_by_role("alert").filter(has_text="削除済みのユーザーです")).to_be_visible()
    capture(page, "membership-retired-user-rejected", "画面を開いた後に退会した人には所属を付与しない")
    memberships = api.get("/api/workspace", headers=admin).raise_for_status().json()["memberships"]
    assert not any(m["unit_id"] == key and m["subject"] == retiring for m in memberships)

    people_list = editor()
    expect(people_list.locator(f'option[value="{retiring}"]')).to_have_count(0)
    saved = save(active, "名簿担当", "yes")
    assert saved.ok and (saved.json()["subject"], saved.json()["leader"]) == (active, True)
    expect(
        page.get_by_role("status").filter(has_text="所属と役職を保存しました"),
        "[membership-current-saved]",
    ).to_be_visible()
    roster = page.get_by_role("table", name="直接の所属メンバー")
    record = roster.get_by_role("row").filter(has_text=active_mail)
    expect(record).to_contain_text("名簿担当")
    expect(record.get_by_text("リーダー", exact=True)).to_be_visible()
    capture(page, "membership-current-user-saved", "名簿に残る人を選ぶと所属と役職が一覧に表示される")


def test_project_transfer_keeps_usage_from_the_legacy_url(
    portal_session: PortalSession, request: pytest.FixtureRequest
) -> None:
    """管理画面から既存プロジェクトを移管しても、承認済みの利用者が従来のURLと新しいURLを使える。"""
    api, page, capture = portal_session
    admin, provider, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    target = "finance-successor"
    title = "経理サービス統合先"
    for key, kind, name in ((target, "project", title), ("not-project", "department", "総務部")):
        api.put(
            f"/api/workspace/units/{key}", headers=admin, json={"kind": kind, "name": name}
        ).raise_for_status()
    asset, _, original = approved(api, provider, user)
    expected = api.get(original, headers=invocation_headers(api, user)).raise_for_status().json()
    path = "/api/requests"
    before = api.get(path, headers=user, params={"asset_id": asset}).raise_for_status().json()
    assert [(row["project"], row["status"]) for row in before] == [("finance", "approved")]

    open_portal(api, page, "管理者")
    navigate(page, "プロジェクト")
    page.get_by_role("link", name="finance", exact=True).click()
    open_form(page, "移管・削除")
    choices = page.get_by_label("移管先", exact=True)
    destinations = {option.get_attribute("value") for option in choices.locator("option").all()}
    assert {"", target} <= destinations
    assert {"finance", "not-project"}.isdisjoint(destinations)
    choices.select_option(target)
    capture(page, "project-transfer-target", "元のプロジェクトから同じ種類の移管先を選ぶ")
    page.get_by_role("button", name="プロジェクトを移管", exact=True).click()
    confirm = page.get_by_role("dialog", name="プロジェクトの移管を確認")
    with page.expect_response(
        lambda response: (
            response.request.method == "POST"
            and response.url.endswith("/api/workspace/units/finance/transfer")
        )
    ) as transfer:
        confirm.get_by_role("button", name="移管する", exact=True).click()
    assert transfer.value.ok
    expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
    expect(
        page.get_by_role("status").filter(has_text="プロジェクトを移管しました"),
        "[project-transfer-continued-usage]",
    ).to_be_visible()
    expect(
        page.get_by_role("table", name="直接の所属メンバー")
        .get_by_role("row")
        .filter(has_text="consumer")
    ).to_have_count(1)
    capture(page, "project-transfer-members", "移管後のプロジェクトに利用者が引き継がれる")
    after = api.get(path, headers=user, params={"asset_id": asset}).raise_for_status().json()
    assert [(row["project"], row["status"]) for row in after] == [(target, "approved")]
    stable = ("asset_id", "environment", "status", "reason")
    assert {field: after[0][field] for field in stable} == {field: before[0][field] for field in stable}
    token = invocation_headers(api, user, project=target)
    for route in (original, original.replace("/finance/", "/" + target + "/")):
        invoked = api.get(route, headers=token)
        assert invoked.status_code == 200 and invoked.json() == {**expected, "project": target}
    request.node.user_properties.append(
        (
            "finding",
            "新たに申請せず、移管先の利用者が旧URLと新URLを呼び出し、両方でHTTP 200と同じ本文を確認した。",
        )
    )


def test_reload_uses_current_provider_navigation(
    portal_session: PortalSession, request: pytest.FixtureRequest
) -> None:
    """提供者のログインを保ったまま所属を外すと、再読み込みで現在の権限に切り替わる。"""
    api, page, capture = portal_session
    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    register = page.get_by_role("button", name="APIを登録", exact=True)
    expect(register).to_be_visible()
    capture(page, "provider-before-membership-removal", "提供元に所属している間の登録画面")

    browser = page.context.browser
    assert browser is not None
    manager = browser.new_page()
    try:
        open_portal(api, manager, "管理者")
        navigate(manager, "プロジェクト")
        manager.get_by_role("link", name="supply", exact=True).click()
        member = (
            manager.get_by_role("table", name="直接の所属メンバー")
            .get_by_role("row")
            .filter(has_text="provider")
        )
        manager.once("dialog", lambda dialog: dialog.accept())
        with manager.expect_response(
            lambda response: (
                response.request.method == "DELETE" and "/api/workspace/memberships?" in response.url
            )
        ) as removal:
            member.get_by_role("button", name="所属を解除", exact=True).click()
        assert removal.value.ok and removal.value.json()["removed"]
        expect(member).to_have_count(0)
    finally:
        manager.close()

    requested: list[str] = []
    page.on("request", lambda sent: requested.append(sent.url))
    with page.expect_response(lambda response: response.url.endswith("/api/me")) as refresh:
        page.reload()
    assert refresh.value.ok and "inventory" not in refresh.value.json()["allowed_screens"]
    expect(page.get_by_role("alert"), "[removed-membership-notice]").to_contain_text(
        "この画面を開く権限がありません"
    )
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(register).to_have_count(0)
    expect(page.get_by_role("link", name="提供するAPI", exact=True)).to_have_count(0)
    assert not any("inventory=true" in url for url in requested)
    capture(page, "provider-after-membership-removal", "所属を外れた後の画面と提供者メニュー")
    navigate(page, "APIカタログ")
    expect(page.get_by_role("heading", name="APIカタログ", exact=True)).to_be_visible()
    request.node.user_properties.append(
        (
            "finding",
            "ログインは継続。所属解除後の再読み込みで提供するAPIは非表示になり、提供一覧の通信なし。APIカタログは閲覧できた。",
        )
    )
