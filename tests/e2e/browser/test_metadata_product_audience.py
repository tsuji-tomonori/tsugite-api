"""管理者が設定した任意属性を、提供者がカタログの公開条件として選べることを確かめる。"""

import re
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で属性の公開条件を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で属性の公開条件を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で属性の公開条件を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅の暗色で属性の公開条件を確認する。"),
        ),
    ],
)
def test_metadata_value_becomes_catalog_audience(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """標準項目と任意属性を区別し、任意の公開値を所属と商品の公開条件の両方に使える。"""
    api, admin_page, capture = portal_session
    owner, admin, user = (headers(api, role) for role in ("provider", "admin", "consumer"))
    admin_page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, admin_page, "管理者")
    admin_page.get_by_label("表示モード").select_option(mode)
    expect(admin_page.locator("html")).to_have_attribute("data-mode", mode)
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

    api.put(
        "/api/workspace/metadata/internal-record",
        headers=admin,
        json={"label": "管理用区分", "public_values": False},
    ).raise_for_status()
    api.put(
        "/api/workspace/units/internal-training",
        headers=admin,
        json={"name": "内部確認のみ", "kind": "internal-record"},
    ).raise_for_status()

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
    viewport = {"width": width, "height": 844}
    public_name = "一般公開の照合用API"
    public = (
        api.post(
            "/api/apis",
            headers=owner,
            json={**FORM, "name": public_name, "slug": "metadata-reference"},
        )
        .raise_for_status()
        .json()
    )
    publish_asset(api, "/api/apis/" + public["id"], owner, admin).raise_for_status()
    api.put(
        "/api/workspace/units/audience-control",
        headers=admin,
        json={"name": "対照のプロジェクト", "kind": "project"},
    ).raise_for_status()
    observer_email = "audience-observer@example.test"
    api.post(
        "/api/members",
        headers=admin,
        json={"email": observer_email, "full_name": "合成 対照利用者", "project": "audience-control"},
    ).raise_for_status()
    provider, reader, observer = (browser.new_page(viewport=viewport) for _ in range(3))
    try:
        open_portal(api, provider, "提供チーム")
        provider.get_by_label("表示モード").select_option(mode)
        expect(provider.locator("html")).to_have_attribute("data-mode", mode)
        navigate(provider, "提供するAPI")
        provider.get_by_role("link", name=name, exact=True).click()
        summary = provider.get_by_text("公開範囲と承認ルール", exact=True)
        summary.click()
        provider.get_by_label("カタログの公開範囲", exact=True).select_option("restricted")
        audience = provider.get_by_role(
            "group", name="公開先のメタデータ（いずれかの値に所属）", exact=True
        )
        check = audience.get_by_role("checkbox", name="担当分野 / 外部連携", exact=True)
        expect(check, "[metadata-product-choice]").to_be_visible()
        expect(provider.get_by_text("内部確認のみ", exact=False)).to_have_count(0)
        titles = provider.get_by_label("自動承認する役職", exact=False)
        expect(titles).to_have_value("")
        check.check()
        expect(titles).to_have_value("")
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
        assert policy["auto_departments"] == policy["auto_titles"] == []
        assert api.get(path, headers=user).raise_for_status().json()["name"] == name
        open_portal(api, reader, "利用チーム")
        reader.get_by_label("表示モード").select_option(mode)
        expect(reader.locator("html")).to_have_attribute("data-mode", mode)
        navigate(reader, "APIカタログ")
        expect(reader.get_by_role("link", name=name, exact=True)).to_be_visible()
        capture(reader, "metadata-assigned-catalog", "指定した属性値の所属者が開いたカタログ")
        reader.get_by_role("link", name=name, exact=True).click()
        expect(reader.get_by_role("link", name="利用申請へ進む", exact=True)).to_be_visible()

        observer.goto(str(api.base_url))
        observer.get_by_text("追加したユーザーでログイン", exact=True).click()
        observer.get_by_label("登録メールアドレス").fill(observer_email)
        observer.get_by_role("button", name="このユーザーでログイン").click()
        observer.get_by_label("表示モード").select_option(mode)
        expect(observer.locator("html")).to_have_attribute("data-mode", mode)
        navigate(observer, "担当分野")
        observer.get_by_role("link", name="外部連携", exact=True).click()
        expect(observer.get_by_role("heading", name="外部連携", exact=True)).to_be_visible()
        expect(observer.get_by_role("heading", name="直接の所属メンバー", exact=True)).to_be_visible()
        expect(
            observer.get_by_text("表示できるメンバーはいません。", exact=True),
            "[metadata-public-value-without-roster]",
        ).to_be_visible()
        expect(observer.get_by_role("table", name="直接の所属メンバー")).to_have_count(0)
        capture(
            observer,
            "metadata-public-name-no-roster",
            "別の所属では公開された属性名だけを読み、名簿は表示しない",
        )

        navigate(observer, "APIカタログ")
        expect(observer.get_by_role("link", name=public_name, exact=True)).to_be_visible()
        expect(
            observer.get_by_role("link", name=name, exact=True),
            "[metadata-unassigned-catalog-excludes-restricted-product]",
        ).to_have_count(0)
        capture(
            observer, "metadata-unassigned-catalog", "一般公開の商品はあり、属性で制限した商品は対象外"
        )
    finally:
        provider.close()
        reader.close()
        observer.close()
