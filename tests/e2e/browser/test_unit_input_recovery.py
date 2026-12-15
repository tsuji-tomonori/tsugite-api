"""組織の作成画面で、入力エラーの項目を修正して正しい親に保存する。"""

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("label", "kind"),
    [
        pytest.param(
            "部署",
            "department",
            id="department",
            marks=pytest.mark.case_detail("部署作成で識別子を修正する"),
        ),
        pytest.param(
            "プロジェクト",
            "project",
            id="project",
            marks=pytest.mark.case_detail("プロジェクト作成で識別子を修正する"),
        ),
    ],
)
def test_unit_input_recovery(portal_session: PortalSession, label: str, kind: str) -> None:
    """狭幅の明暗で既存の名称エラーと識別子エラーを区別し、修正時だけ保存する。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    parent_id = "test-parent"
    root = "/api/workspace/units/"
    api.put(
        root + parent_id, headers=admin, json={"kind": "department", "name": "試験親部署"}
    ).raise_for_status()
    page.set_viewport_size({"width": 390, "height": 850})
    open_portal(api, page, "管理者")
    for mode in ("light", "dark"):
        page.get_by_label("表示モード").select_option(mode)
        expect(page.locator("html")).to_have_attribute("data-mode", mode)
        navigate(page, label)
        page.get_by_role("link", name=label + "を作成", exact=True).click()
        key, name = (page.locator("#org-unit-" + x) for x in ("id", "name"))
        parent = page.locator("#org-parent")
        button = page.get_by_role("button", name="保存", exact=True)
        valid = f"test-{kind}-{mode}"
        parent.select_option(parent_id)
        key.fill(valid)
        long_name = "名" * 121
        name.fill(long_name)

        def unit_put(res):
            return res.request.method == "PUT" and root in res.url

        before = api.get("/api/workspace", headers=admin).raise_for_status().json()
        with page.expect_response(unit_put) as invalid_name:
            button.press("Enter")
        assert invalid_name.value.status == 422
        expect(name).to_have_value(long_name)
        expect(key).to_have_value(valid)
        expect(parent).to_have_value(parent_id)
        expect(name).to_have_attribute("aria-invalid", "true")
        expect(name).to_be_focused()

        corrected = "修正した組織 " + mode
        name.fill(corrected)
        key.fill("Bad-id")
        with page.expect_response(unit_put) as invalid_key:
            button.press("Enter")
        assert invalid_key.value.status == 422
        expect(key, "[unit-invalid-id]").to_have_attribute("aria-invalid", "true")
        expect(key).to_be_focused()
        expect(key).to_have_attribute("aria-describedby", "org-unit-id-error")
        expect(page.locator("label:has(#org-unit-id) + #org-unit-id-error")).to_have_text(
            "識別子を確認してください"
        )
        expect(key).to_have_value("Bad-id")
        expect(name).to_have_value(corrected)
        expect(parent).to_have_value(parent_id)
        assert api.get("/api/workspace", headers=admin).raise_for_status().json() == before
        capture(page, f"unit-invalid-{kind}-{mode}", "識別子の直下にエラーを表示して入力を保持")

        key.fill(valid)
        expect(page.locator("#org-unit-id-error")).to_have_count(0)
        with page.expect_response(unit_put) as saved:
            button.press("Enter")
        assert saved.value.status == 200
        unit = saved.value.json()
        assert (unit["id"], unit["kind"], unit["name"], unit["parent"]) == (
            valid,
            kind,
            corrected,
            parent_id,
        )
        expect(page.get_by_role("heading", name="試験親部署 / " + corrected, exact=True)).to_be_visible()
        after = api.get("/api/workspace", headers=admin).raise_for_status().json()
        listed = [item for item in after["units"] if item["id"] == valid]
        assert len(listed) == 1 and listed[0]["parent"] == parent_id
        capture(page, f"unit-corrected-{kind}-{mode}", "入力を修正し選んだ親部署に保存した状態")
