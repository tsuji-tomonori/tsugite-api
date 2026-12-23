"""API商品の環境ごとに設定した利用の審査順が保存され、申請時の判断に使われることを確かめる。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            width,
            theme,
            id=case,
            marks=pytest.mark.case_detail(f"幅{width}pxの{theme}で検証環境の条件を保存する"),
        )
        for case, width, theme in DEFAULT_CAPTURE_CASES
    ],
)
def test_provider_edits_sandbox_requirements(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """提供者が検証の自動承認と本番の二段階の承認順を保存し、両環境の申請結果が分かれる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    asset = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    path = "/api/apis/" + asset["id"]
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    edit = page.get_by_role("button", name="内容を編集", exact=True)
    edit.click()
    page.locator("#approval-summary").click()
    sandbox = page.locator("#conditions-sandbox")
    production = page.locator("#conditions-production")
    sandbox.get_by_text("基本版（検証）の利用・承認条件", exact=True).click()
    sandbox.get_by_label("承認フロー", exact=True).select_option("auto")
    instructions = "検証用データだけを使ってください。"
    terms = "検証の利用規約に同意します。"
    field_name = "テスト計画番号"
    sandbox.locator("#offer-sandbox-instructions").fill(instructions)
    sandbox.locator("#offer-sandbox-terms").fill(terms)
    sandbox.get_by_role("button", name="申請項目を追加", exact=True).click()
    sandbox.locator("#offer-sandbox-fields .field-name").fill(field_name)
    expect(sandbox.locator("#offer-sandbox-fields .field-required")).to_be_checked()
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth === 390 && innerWidth === 390")
    capture_scene(request.node, page, 445, 4, "provider", sandbox)
    capture_image(
        request.node,
        request.node.name,
        page,
        "sandbox-environment-requirements",
        "検証環境の注意、同意必須の利用規約と必須項目",
    )
    capture_image(
        request.node,
        request.node.name,
        sandbox,
        "sandbox-environment-fields",
        "選んだ検証環境の編集欄を拡大して確認",
    )
    production.get_by_text("本番の利用・承認条件", exact=True).click()
    production.get_by_label("承認フロー", exact=True).select_option("custom")
    production.get_by_text("カスタム承認の順番", exact=True).click()
    add = production.get_by_role("button", name="承認段階を追加")
    stages = page.locator("#offer-production-steps select")
    add.click()
    stages.nth(0).select_option("admin")
    add.click()
    stages.nth(1).select_option("project_leader")
    save = page.get_by_role("button", name="変更を保存", exact=True)
    page.once("dialog", lambda confirm: confirm.accept())
    with page.expect_response(
        lambda response: response.request.method == "PUT" and urlsplit(response.url).path == path
    ) as update:
        save.press("Enter")
    assert update.value.ok
    offers = api.get(path, headers=owner).raise_for_status().json()["offers"]
    assert offers["sandbox"]["route"] == "auto"
    assert offers["sandbox"]["instructions"] == instructions
    assert offers["sandbox"]["terms"] == terms
    assert offers["sandbox"]["fields"] == [{"label": field_name, "required": True, "allowed_values": []}]
    assert not offers["production"].get("terms") and not offers["production"].get("fields")
    assert offers["production"]["route"] == "custom"
    assert offers["production"]["steps"] == ["admin", "project_leader"]

    edit.click()
    page.locator("#approval-summary").click()
    sandbox.get_by_text("基本版（検証）の利用・承認条件", exact=True).click()
    expect(sandbox.get_by_label("承認フロー", exact=True)).to_have_value("auto")
    production.get_by_text("本番の利用・承認条件", exact=True).click()
    expect(production.get_by_label("承認フロー", exact=True)).to_have_value("custom")
    expect(stages.nth(0)).to_have_value("admin")
    expect(stages.nth(1), "[usage-review-keeps-order]").to_have_value("project_leader")
    capture(page, "saved-environment-routes", "読み戻した検証の自動承認と本番の二段階の承認順")

    publish_asset(api, path, owner).raise_for_status()
    displayed = api.get(path, headers=user).raise_for_status().json()["offers"]["sandbox"]
    version = displayed["version"]
    required = {"environment": "sandbox", "project": "finance", "reason": "要件不足"}
    absent_version = api.post(path + "/requests", headers=user, json=required)
    assert absent_version.status_code == 409
    denied = api.post(
        path + "/requests",
        headers=user,
        json={**required, "offer_version": version, "terms_accepted": True},
    )
    assert denied.status_code == 422 and field_name in denied.json()["detail"]
    denied = api.post(
        path + "/requests",
        headers=user,
        json={**required, "offer_version": version, "answers": {field_name: "PLAN-412"}},
    )
    assert denied.status_code == 422 and "同意" in denied.json()["detail"]
    submissions = {
        env: api.post(
            path + "/requests",
            headers=user,
            json={
                "environment": env,
                "project": "finance",
                "reason": "棚卸試験",
                **(
                    {
                        "offer_version": version,
                        "terms_accepted": True,
                        "answers": {field_name: "PLAN-412"},
                    }
                    if env == "sandbox"
                    else {}
                ),
            },
        )
        .raise_for_status()
        .json()
        for env in ("sandbox", "production")
    }
    assert submissions["sandbox"]["status"] == "approved"
    pending = submissions["production"]
    assert pending["status"] == "pending" and pending["stage"] == "admin"
    next_stage = (
        api.post(
            "/api/requests/" + pending["id"],
            headers=headers(api, "admin"),
            json={
                "action": "approve",
                "reason": "本番での利用目的を確認",
                "revision": pending["revision"],
            },
        )
        .raise_for_status()
        .json()
    )
    assert next_stage["status"] == "pending" and next_stage["stage"] == "project_leader"
