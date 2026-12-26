"""管理者が設定した任意属性を、別のセッションで本人が確認できることを検証する。"""

import os

import pytest
from playwright.sync_api import expect, sync_playwright

from tests.support.catalog_journey import navigate
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で本人の属性値と役割を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で本人の属性値と役割を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色で本人の属性値と役割を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅・暗色で本人の属性値と役割を確認する。"),
        ),
    ],
)
def test_metadata_assignment_console(tmp_path, request, width: int, mode: str) -> None:
    """本人に割り当てた雇用区分・役割だけが、別のセッションでも表示される。"""
    env = {
        **os.environ,
        "TSUGITE_DEMO": "1",
        "DATABASE_URL": "sqlite:///" + str(tmp_path / "metadata.db"),
    }
    with serve_portal(env) as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        viewport = {"width": width, "height": 900}
        admin = browser.new_page(viewport=viewport)
        admin.goto(url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        admin.get_by_label("表示モード").select_option(mode)
        expect(admin.locator("html")).to_have_attribute("data-mode", mode)
        navigate(admin, "属性一覧")
        fields = admin.get_by_role("table", name="メタデータ項目")
        expect(fields.get_by_text("標準項目", exact=True)).to_have_count(2)
        admin.get_by_role("link", name="項目を追加").click()
        admin.get_by_label("項目名").fill("雇用区分")
        admin.get_by_label("キー", exact=False).fill("employment")
        admin.get_by_role("button", name="保存", exact=True).click()
        expect(fields.get_by_role("link", name="雇用区分")).to_be_visible()
        navigate(admin, "雇用区分")
        admin.get_by_role("link", name="値を追加").click()
        admin.get_by_label("名称", exact=True).fill("業務委託")
        admin.get_by_label("識別子", exact=True).fill("contractor")
        admin.get_by_role("button", name="保存", exact=True).click()
        admin.get_by_role("link", name="メンバーを追加").click()
        admin.get_by_label("ユーザー", exact=True).select_option("consumer")
        admin.get_by_label("グループ内の役割").fill("契約窓口")
        admin.get_by_label("メンバーの閲覧権限").select_option("yes")
        admin.get_by_role("button", name="所属を保存").click()
        members = admin.get_by_role("table", name="直接の所属メンバー")
        expect(members).to_contain_text("consumer")
        expect(members).to_contain_text("契約窓口")
        capture_image(
            request.node,
            request.node.name,
            admin,
            "metadata-role-assigned",
            "管理者が割り当てた本人の雇用区分と役割",
        )

        navigate(admin, "雇用区分")
        admin.get_by_role("link", name="値を追加").click()
        admin.get_by_label("名称", exact=True).fill("正社員")
        admin.get_by_label("識別子", exact=True).fill("employee")
        admin.get_by_role("button", name="保存", exact=True).click()
        admin.get_by_role("link", name="メンバーを追加").click()
        admin.get_by_label("ユーザー", exact=True).select_option("provider")
        admin.get_by_label("グループ内の役割").fill("別の連絡係")
        admin.get_by_role("button", name="所属を保存").click()
        expect(members).to_contain_text("provider")
        user = browser.new_page(viewport=viewport)
        user.goto(url)
        user.get_by_role("button", name="利用チーム", exact=True).click()
        user.get_by_label("表示モード").select_option(mode)
        expect(user.locator("html")).to_have_attribute("data-mode", mode)
        navigate(user, "自分のプロフィール")
        user.get_by_role("button", name="所属・役割", exact=True).click()
        profile = user.get_by_role("table", name="利用者のメタデータ")
        employment = profile.get_by_role("row").filter(has_text="雇用区分")
        expect(employment).to_have_count(1)
        expect(employment.get_by_role("cell", name="業務委託", exact=True)).to_be_visible()
        expect(
            employment.get_by_role("cell", name="リーダー / 契約窓口", exact=True),
            "[profile-attribute-role] 本人の役割名とリーダー表示を保持する",
        ).to_be_visible()
        expect(profile).not_to_contain_text("正社員")
        expect(profile).not_to_contain_text("別の連絡係")
        expect(profile.get_by_role("row").filter(has_text="プロジェクト")).to_contain_text("finance")
        capture_image(
            request.node,
            request.node.name,
            user,
            "user-metadata",
            "本人の雇用区分・グループ内の役割と所属プロジェクトを確認",
        )
        navigate(user, "属性一覧")
        expect(user.get_by_role("link", name="項目を追加")).to_have_count(0)
        browser.close()


def test_metadata_supervisor_console(tmp_path, request):
    """公開範囲を3通り切り替え、上長に表示する兼務先の名称・メンバー・操作を確認する。"""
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
        put("memberships", unit_id="cross", subject="auditor")
        admin.goto(url)
        admin.get_by_role("button", name="管理者", exact=True).click()
        navigate(admin, "属性一覧")
        fields = admin.get_by_role("table", name="メタデータ項目")
        project_link = admin.get_by_role("link", name="プロジェクト", exact=True)
        row = fields.get_by_role("row").filter(has=project_link)

        def set_visibility(value):
            row.get_by_role("link", name="設定を編集").click()
            scope = admin.get_by_label("値の名称を見られる人")
            expect(scope.locator("option[value=all]"), "[metadata-public-scope-label]").to_have_text(
                "全利用者"
            )
            scope.select_option(value)
            admin.get_by_role("button", name="保存", exact=True).click()
            expect(row).to_be_visible()

        set_visibility("leader:department")
        expect(row).to_contain_text("所属者の部署のリーダー")
        lead = browser.new_page()
        lead.goto(url)
        lead.get_by_role("button", name="利用チーム", exact=True).click()
        navigate(lead, "プロジェクト")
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
        projects.get_by_role("link", name="共同調査").click()
        members = lead.get_by_role("table", name="直接の所属メンバー")
        expect(members.get_by_role("row").filter(has_text="provider")).to_be_visible()
        expect(members.get_by_role("row").filter(has_text="auditor")).to_have_count(0)
        expect(lead.get_by_role("link", name="所属を編集")).to_have_count(0)
        expect(lead.get_by_role("button", name="所属を解除")).to_have_count(0)
        capture_image(
            request.node,
            "metadata",
            lead,
            "metadata-related-roster",
            "上長が見られる部下の兼務先とその所属",
        )
        set_visibility("assigned")
        navigate(lead, "プロジェクト")
        expect(projects.get_by_role("link", name="共同調査")).to_have_count(0)
        set_visibility("all")
        lead.reload()
        expect(projects.get_by_role("link", name="共同調査")).to_be_visible(timeout=30000)
        expect(projects.get_by_role("link", name="別部署の案件")).to_be_visible()
        browser.close()
