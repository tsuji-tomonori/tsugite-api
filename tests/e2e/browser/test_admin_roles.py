"""名簿から個人の管理者権限を付与・剥奪する。"""

import os
from urllib.parse import quote, urlsplit

import httpx
import pytest
from playwright.sync_api import Response, expect, sync_playwright

from tests.e2e.browser.test_workspace_console import menu
from tests.support.catalog import headers
from tests.support.guide_pages import guide_page
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_image, capture_screen


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で同じ所属のまま管理権限を切り替える。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で同じ所属のまま管理権限を切り替える。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色で同じ所属のまま管理権限を切り替える。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅・暗色で同じ所属のまま管理権限を切り替える。"),
        ),
    ],
)
def test_manage_admin_role(tmp_path, request, width: int, mode: str) -> None:
    """選んだ一人の管理権限だけを付与・剥奪し、同じ所属を保つ。"""
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'roles.db'}"}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as directory,
        sync_playwright() as pw,
    ):
        incumbent = headers(directory, "admin")
        email = "rotation@example.test"
        invited = (
            directory.post(
                "/api/members",
                headers=incumbent,
                json={"email": email, "full_name": "合成 交代担当", "project": "supply"},
            )
            .raise_for_status()
            .json()
        )
        colleague = headers(directory, email)

        def current(account):
            return directory.get("/api/me", headers=account).raise_for_status().json()

        subject = invited["subject"]
        assert current(colleague)["subject"] == subject
        endpoint = "/api/members/" + quote(subject, safe="") + "/admin-role"
        assert current(colleague)["projects"] == ["supply"]
        assert current(colleague)["admin"] is False and current(incumbent)["admin"] is True

        def is_target_update(response: Response) -> bool:
            return response.request.method == "PUT" and urlsplit(response.url).path == endpoint

        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(viewport={"width": width, "height": 960})
        page.on("dialog", lambda dialog: dialog.accept())
        page.goto(url)
        page.get_by_role("button", name="管理者", exact=True).click()
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        menu(page, "ユーザー管理")
        table = page.get_by_role("table", name="登録ユーザー")
        row = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name=email, exact=True))
        primary = (width, mode) == (1440, "light")
        if primary:
            capture_screen(request.node, page, "admin", "開始", "管理者権限")
        row.get_by_role("link", name="権限・アカウントの詳細", exact=True).click()
        expect(page.get_by_role("heading", name=email, exact=True)).to_be_visible()
        grant = page.get_by_role("button", name="管理者権限を付与", exact=True)
        if primary:
            guide_page(grant, "member-4")
            capture_screen(request.node, page, "admin", "判断前", "管理者権限")
        with page.expect_response(is_target_update) as added:
            grant.press("Enter")
        assert added.value.ok and added.value.request.post_data_json == {"admin": True}
        expect(page.get_by_text("管理者権限　あり", exact=True)).to_be_visible()
        assert current(colleague)["admin"] is True and current(colleague)["projects"] == ["supply"]
        assert current(incumbent)["admin"] is True
        if primary:
            capture_screen(request.node, page, "admin", "完了", "管理者権限")
        capture_image(
            request.node, request.node.name, page, "multiple-admins", "選んだ利用者に管理者権限を付与"
        )
        with page.expect_response(is_target_update) as removed:
            page.get_by_role("button", name="管理者権限を剥奪", exact=True).click()
        assert removed.value.ok and removed.value.request.post_data_json == {"admin": False}
        expect(page.get_by_text("管理者権限　なし", exact=True)).to_be_visible()
        assert current(colleague)["admin"] is False and current(colleague)["projects"] == ["supply"]
        assert current(incumbent)["admin"] is True
        menu(page, "ユーザー管理")
        expect(row.get_by_role("cell", name="なし", exact=True)).to_be_visible()
        expect(
            row.get_by_role("cell", name="supply", exact=True),
            "[admin-role-project-retained]",
        ).to_be_visible()
        capture_image(
            request.node,
            request.node.name,
            page,
            "admin-role-same-membership",
            "剥奪後も同じ利用者と所属を表示",
        )
        browser.close()
