"""提供者が選んだ環境の部署条件とトークン上限を設定し、保存後に同じ対象を照合する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate, open_product_page
from tests.support.screenshots import capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            width,
            theme,
            id=case,
            marks=pytest.mark.case_detail(f"幅{width}px・{theme}で検証環境の自動承認と上限を照合する"),
        )
        for case, width, theme in DEFAULT_CAPTURE_CASES
    ],
)
def test_provider_saves_independent_environment_policy(
    portal_session: PortalSession, width: int, theme: str, request: pytest.FixtureRequest
) -> None:
    """部署一致と不一致の扱いを示し、選択環境だけの上限と条件を確定後に同じ商品で読み戻す。"""
    api, page, capture = portal_session
    owner, admin = (headers(api, role) for role in ("provider", "admin"))
    name = "合成入出庫予定"
    department = "synthetic-stock-office"
    api.put(
        "/api/workspace/units/" + department,
        headers=admin,
        json={"name": "合成物流企画部", "kind": "department"},
    ).raise_for_status()
    draft = (
        api.post(
            "/api/apis",
            headers=owner,
            json={
                **FORM,
                "name": name,
                "offers": {
                    "sandbox": {"route": "department_provider", "terms": "検証用の規約"},
                    "production": {
                        "route": "provider",
                        "terms": "本番用の規約",
                        "token_lifetime_minutes": 45,
                    },
                },
            },
        )
        .raise_for_status()
        .json()
    )
    path = "/api/apis/" + draft["id"]
    publish_asset(api, path, owner, admin).raise_for_status()
    page.set_viewport_size({"width": width, "height": 930})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "提供するAPI")
    page.get_by_role("link", name=name, exact=True).click()
    edit = page.get_by_role("button", name="内容を編集", exact=True)
    edit.press("Enter")
    page.locator("#approval-summary").press("Enter")
    sandbox = page.locator("#conditions-sandbox")
    sandbox.get_by_text("基本版（検証）の利用・承認条件", exact=True).press("Enter")
    saves = []

    def writes(request):
        if request.method == "PUT" and urlsplit(request.url).path == path:
            saves.append(request.method)

    page.on("request", writes)
    auto = sandbox.get_by_role("group", name="属性で自動承認")
    auto.get_by_label("自動承認する申請者の部署").select_option(department)
    expect(auto).to_contain_text("不一致の申請は設定済みの手動審査")
    expect(auto).to_contain_text("規約への同意と必須の回答")
    expect(sandbox.get_by_label("承認フロー", exact=True)).to_have_value("department_provider")
    assert saves == []
    capture_scene(request.node, page, 445, 8, "provider", auto)
    capture(auto, "environment-department-rule", "検証環境の部署一致と不一致、規約の同意を確認")

    limits = sandbox.get_by_role("group", name="トークンの有効期間")
    cap = limits.get_by_label("この環境のトークン上限")
    cap.select_option("30")
    expect(cap, "[environment-token-setting]").to_have_value("30")
    expect(limits).to_contain_text("最も短い上限")
    expect(limits).to_contain_text("発行済みのトークンの次回呼び出し")
    limits.get_by_label("上限を確認する自身のプロジェクト").select_option("supply")
    limits.get_by_role("button", name="適用する上限を確認", exact=True).press("Enter")
    expect(limits.get_by_role("status")).to_have_text("所属先の上限：60分。適用する上限：30分。")
    cap.select_option("20")
    expect(limits.get_by_role("status")).to_be_empty()
    cap.select_option("30")
    limits.get_by_role("button", name="適用する上限を確認", exact=True).press("Enter")
    expect(limits.get_by_role("status")).to_have_text("所属先の上限：60分。適用する上限：30分。")
    assert saves == []
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture_scene(request.node, page, 445, 17, "provider", limits)
    capture(limits, "environment-token-rule", "検証のトークン上限30分と最も短い上限を採用する規則")

    def response_is_save(response):
        return response.request.method == "PUT" and urlsplit(response.url).path == path

    with page.expect_response(response_is_save) as reply:
        page.get_by_role("button", name="変更を保存", exact=True).press("Enter")
    assert reply.value.ok and saves == ["PUT"]
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/api/" + draft["id"])
    open_product_page(page, "公開範囲")
    page.get_by_text("保存済みの環境別利用設定", exact=True).press("Enter")
    saved = page.get_by_role("region", name="基本版（検証）の保存済み利用設定")
    expect(saved).to_contain_text("保存済み")
    expect(saved).to_contain_text("公開範囲：全員")
    expect(saved).to_contain_text("規約への同意：必須")
    expect(saved).to_contain_text("自動承認：合成物流企画部に所属")
    expect(saved).to_contain_text("所属部署が承認 → 提供者が承認")
    expect(saved, "[environment-token-rule-kept]").to_contain_text("この環境の有効期間上限：30分")
    other = page.get_by_role("region", name="本番の保存済み利用設定")
    expect(other).to_contain_text("この環境の有効期間上限：45分")
    expect(other).not_to_contain_text("合成物流企画部")
    capture_scene(request.node, page, 445, 21, "provider", saved)
    capture(saved, "environment-policy-saved", "検証環境に保存した部署条件、手動審査順、上限の内訳")
    offers = api.get(path, headers=owner).raise_for_status().json()["offers"]
    assert offers["sandbox"]["auto_department"] == department
    assert offers["sandbox"]["token_lifetime_minutes"] == 30
    assert offers["sandbox"]["terms"] == "検証用の規約"
    assert offers["production"]["token_lifetime_minutes"] == 45
    assert offers["production"]["terms"] == "本番用の規約"
    assert "auto_department" not in offers["production"]
