"""管理者が設定した任意属性を、提供者がカタログの公開条件として選べることを確かめる。"""

import re
from urllib.parse import urlsplit

from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def test_metadata_value_becomes_catalog_audience(portal_session: PortalSession) -> None:
    """標準項目と任意属性を区別し、任意の公開値を所属と商品の公開条件の両方に使える。"""
    api, admin_page, capture = portal_session
    owner, admin, user = (headers(api, role) for role in ("provider", "admin", "consumer"))
    open_portal(api, admin_page, "管理者")
    for label in ("部署", "プロジェクト"):
        navigate(admin_page, label)
        count = admin_page.get_by_text(re.compile(r"^全 \d+ 件$"))
        create = admin_page.get_by_role("link", name=label + "を作成", exact=True)
        expect(count).to_be_visible()
        expect(create).to_be_visible()
        left, right = count.bounding_box(), create.bounding_box()
        assert left and right and left["x"] + left["width"] < right["x"]
    navigate(admin_page, "属性一覧")
    fields = admin_page.get_by_role("table", name="メタデータ項目")
    for label in ("部署", "プロジェクト"):
        expect(
            fields.get_by_role("row").filter(has_text=label).get_by_text("標準項目", exact=True),
            "[metadata-standard-fields]",
        ).to_be_visible()
    capture(admin_page, "metadata-standard-fields", "標準項目として表示した部署とプロジェクト")
    admin_page.get_by_role("link", name="項目を追加").click()
    admin_page.get_by_label("項目名").fill("担当分野")
    admin_page.get_by_label("キー", exact=False).fill("service-team")
    admin_page.get_by_label("値の名称を見られる人").select_option("all")
    admin_page.get_by_role("button", name="保存", exact=True).click()
    expect(fields.get_by_role("link", name="担当分野", exact=True)).to_be_visible()
    navigate(admin_page, "担当分野")
    admin_page.get_by_role("link", name="値を追加").click()
    admin_page.get_by_label("名称", exact=True).fill("外部連携")
    admin_page.get_by_label("識別子", exact=True).fill("external-liaison")
    admin_page.get_by_role("button", name="保存", exact=True).click()
    admin_page.get_by_role("link", name="メンバーを追加").click()
    admin_page.get_by_label("ユーザー", exact=True).select_option("consumer")
    admin_page.get_by_label("グループ内の役割").fill("連携窓口")
    admin_page.get_by_label("メンバーの閲覧権限").select_option("no")
    admin_page.get_by_role("button", name="所属を保存", exact=True).click()
    members = admin_page.get_by_role("table", name="直接の所属メンバー")
    expect(members.get_by_role("row").filter(has_text="consumer")).to_contain_text("連携窓口")
    directory = api.get("/api/workspace", headers=owner).raise_for_status().json()
    assert any(row["id"] == "external-liaison" for row in directory["units"])
    assert not any(row["unit_id"] == "external-liaison" for row in directory["memberships"])
    capture(admin_page, "metadata-value-and-role", "公開した属性値に利用者の役割を割り当てた名簿")

    name = "公開条件の確認用API"
    asset = (
        api.post("/api/apis", headers=owner, json={**FORM, "name": name, "slug": "metadata-audience"})
        .raise_for_status()
        .json()
    )
    path = "/api/apis/" + asset["id"]
    publish_asset(api, path, owner, admin).raise_for_status()
    browser = admin_page.context.browser
    assert browser is not None
    provider, reader = browser.new_page(), browser.new_page()
    try:
        open_portal(api, provider, "提供チーム")
        navigate(provider, "提供するAPI")
        provider.get_by_role("link", name=name, exact=True).click()
        summary = provider.get_by_text("公開範囲と承認ルール", exact=True)
        summary.click()
        provider.get_by_label("カタログの公開範囲", exact=True).select_option("restricted")
        check = provider.get_by_role("checkbox", name="担当分野 / 外部連携", exact=True)
        expect(check, "[metadata-product-choice]").to_be_visible()
        check.check()
        with provider.expect_response(
            lambda response: (
                response.request.method == "PUT" and urlsplit(response.url).path == path + "/policy"
            )
        ) as response:
            provider.get_by_role("button", name="公開・承認条件を保存", exact=True).click()
        assert response.value.ok
        expect(provider.get_by_text("公開範囲と承認ルールを保存しました", exact=True)).to_be_visible()
        if not check.is_visible():
            summary.click()
        expect(check).to_be_checked()
        capture(provider, "metadata-selected-for-product", "提供者が公開条件に保存した任意の属性値")
        policy = api.get(path + "/policy", headers=owner).raise_for_status().json()
        assert policy["visibility"] == "restricted" and policy["metadata_values"] == ["external-liaison"]
        assert api.get(path, headers=user).raise_for_status().json()["name"] == name
        open_portal(api, reader, "利用チーム")
        navigate(reader, "APIカタログ")
        expect(reader.get_by_role("link", name=name, exact=True)).to_be_visible()
        capture(reader, "metadata-assigned-catalog", "指定した属性値の所属者が開いたカタログ")
    finally:
        provider.close()
        reader.close()
