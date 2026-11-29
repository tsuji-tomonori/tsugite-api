"""管理者が設定した任意属性を、別のセッションで本人が確認できることを検証する。"""

import os

from playwright.sync_api import expect, sync_playwright

from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


def test_metadata_assignment_console(tmp_path, request):
    """雇用区分を登録して利用者に割り当てると本人のプロフィールに値が表示される。"""
    env = {
        **os.environ,
        "TSUGITE_DEMO": "1",
        "DATABASE_URL": "sqlite:///" + str(tmp_path / "metadata.db"),
    }
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        admin = browser.new_page()
        admin.goto(url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        admin.get_by_role("navigation", name="ポータル").get_by_role(
            "link", name="属性一覧", exact=True
        ).click()
        fields = admin.get_by_role("table", name="メタデータ項目")
        expect(fields.get_by_text("使用中", exact=True)).to_have_count(2)
        admin.get_by_role("link", name="項目を追加").click()
        admin.get_by_label("項目名").fill("雇用区分")
        admin.get_by_label("キー", exact=False).fill("employment")
        admin.get_by_role("button", name="保存", exact=True).click()
        expect(fields.get_by_role("link", name="雇用区分")).to_be_visible()
        admin.get_by_role("navigation", name="ポータル").get_by_role(
            "button", name="雇用区分", exact=True
        ).click()
        admin.get_by_role("link", name="値を追加").click()
        admin.get_by_label("名称", exact=True).fill("業務委託")
        admin.get_by_label("識別子", exact=True).fill("contractor")
        admin.get_by_role("button", name="保存", exact=True).click()
        admin.get_by_role("link", name="メンバーを追加").click()
        admin.get_by_label("ユーザー", exact=True).select_option("consumer")
        admin.get_by_role("button", name="所属を保存").click()
        expect(admin.get_by_role("table", name="直接の所属メンバー")).to_contain_text("consumer")
        user = browser.new_page()
        user.goto(url)
        user.get_by_role("button", name="利用チーム", exact=True).click()
        user.get_by_role("navigation", name="ポータル").get_by_role(
            "link", name="自分のプロフィール", exact=True
        ).click()
        profile = user.get_by_role("table", name="利用者のメタデータ")
        expect(profile.get_by_role("row").filter(has_text="雇用区分")).to_contain_text("業務委託")
        expect(profile.get_by_role("row").filter(has_text="プロジェクト")).to_contain_text("finance")
        capture_image(
            request.node, "metadata", profile, "user-metadata", "本人の雇用区分とプロジェクトを確認"
        )
        user.get_by_role("navigation", name="ポータル").get_by_role(
            "link", name="属性一覧", exact=True
        ).click()
        expect(user.get_by_role("link", name="項目を追加")).to_have_count(0)
        browser.close()


def test_metadata_supervisor_console(tmp_path, request):
    """管理者が部署リーダーへの公開を選ぶと、上長の一覧に部下の兼務先だけが追加される。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite:///" + str(tmp_path / "view.db")}
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        admin = browser.new_page()
        token = admin.request.post(url + "/api/demo/admin").json()["access_token"]

        def put(path, **data):
            result = admin.request.put(
                url + "/api/workspace/" + path, headers={"Authorization": "Bearer " + token}, data=data
            )
            assert result.ok, result.text()

        put("units/sales", name="営業部", kind="department")
        put("units/cross", name="共同調査", kind="project")
        put("units/other", name="別部署の案件", kind="project")
        put("memberships", unit_id="sales", subject="consumer", leader=True)
        put("memberships", unit_id="sales", subject="provider")
        put("memberships", unit_id="cross", subject="provider")
        admin.goto(url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        admin.get_by_role("navigation", name="ポータル").get_by_role(
            "link", name="属性一覧", exact=True
        ).click()
        fields = admin.get_by_role("table", name="メタデータ項目")
        project_link = admin.get_by_role("link", name="プロジェクト", exact=True)
        row = fields.get_by_role("row").filter(has=project_link)
        row.get_by_role("link", name="設定を編集").click()
        admin.get_by_label("値の名称を見られる人").select_option("leader:department")
        admin.get_by_role("button", name="保存", exact=True).click()
        expect(row).to_contain_text("所属者の部署のリーダー")
        lead = browser.new_page()
        lead.goto(url)
        lead.get_by_role("button", name="利用チーム", exact=True).click()
        lead.get_by_role("navigation", name="ポータル").get_by_role(
            "link", name="プロジェクト", exact=True
        ).click()
        projects = lead.get_by_role("table", name="プロジェクト一覧")
        expect(projects.get_by_role("link", name="共同調査")).to_be_visible()
        expect(projects.get_by_role("link", name="別部署の案件")).to_have_count(0)
        capture_image(
            request.node,
            "metadata",
            projects,
            "metadata-supervisor-projects",
            "営業部の上長から見た兼務先",
        )
        browser.close()
