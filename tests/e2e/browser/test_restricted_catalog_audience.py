"""商品の公開先を設定し、別々の所属条件で利用者が商品を探せることを確認する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


def test_restricted_catalog_accepts_each_audience(
    portal_session: PortalSession, request: pytest.FixtureRequest
) -> None:
    """親部署の子にいる人、指定プロジェクトの人、公開属性の直接所属者はそれぞれ商品を開ける。"""
    api, provider, capture = portal_session
    admin, owner = (headers(api, role) for role in ("admin", "provider"))
    membership = "/api/workspace/memberships"
    api.put(
        "/api/workspace/metadata/qualification",
        headers=admin,
        json={"label": "研修区分", "public_values": True},
    ).raise_for_status()
    for unit, name, kind, parent in (
        ("catalog-head", "企画部", "department", ""),
        ("catalog-project", "連携作業", "project", ""),
        ("catalog-child", "企画推進課", "department", "catalog-head"),
        ("catalog-trainee", "修了者", "qualification", ""),
    ):
        api.put(
            f"/api/workspace/units/{unit}",
            headers=admin,
            json={"name": name, "kind": kind, "parent": parent},
        ).raise_for_status()
    api.put(
        membership, headers=admin, json={"subject": "provider", "unit_id": "catalog-project"}
    ).raise_for_status()
    asset = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    path = f"/api/apis/{asset}"
    publish_asset(api, path, owner, admin).raise_for_status()

    open_portal(api, provider, "提供チーム")
    navigate(provider, "提供するAPI")
    provider.get_by_role("link", name="在庫", exact=True).click()
    provider.get_by_text("公開範囲と承認ルール", exact=True).click()
    provider.get_by_label("カタログの公開範囲", exact=True).select_option("restricted")
    for group, label in (
        ("公開先プロジェクト", "連携作業"),
        ("公開先部署", "企画部"),
        ("公開先のメタデータ（いずれかの値に所属）", "研修区分 / 修了者"),
    ):
        option = provider.get_by_role("group", name=group, exact=True).get_by_role(
            "checkbox", name=label, exact=True
        )
        expect(option, "[catalog-audience-scope-selection]").to_be_visible()
        option.check()
    with provider.expect_response(
        lambda response: (
            response.request.method == "PUT" and urlsplit(response.url).path == path + "/policy"
        )
    ) as saved:
        provider.get_by_role("button", name="公開・承認条件を保存", exact=True).click()
    assert saved.value.ok
    expect(provider.get_by_text("公開範囲と承認ルールを保存しました", exact=True)).to_be_visible()
    policy = api.get(path + "/policy", headers=owner).raise_for_status().json()
    assert policy["visibility"] == "restricted"
    assert [policy[k] for k in ("projects", "departments", "metadata_values")] == [
        ["catalog-project"],
        ["catalog-head"],
        ["catalog-trainee"],
    ]

    browser = provider.context.browser
    assert browser is not None
    reader = browser.new_page()
    try:
        open_portal(api, reader, "利用チーム")
        for index, (remove, add, caption) in enumerate(
            (
                ("", "catalog-child", "指定した部署の子に所属する利用者"),
                ("catalog-child", "catalog-project", "指定プロジェクトだけに所属する利用者"),
                ("catalog-project", "catalog-trainee", "選択した任意属性に直接所属する利用者"),
            ),
            1,
        ):
            if remove:
                api.delete(
                    membership, headers=admin, params={"subject": "consumer", "unit_id": remove}
                ).raise_for_status()
            api.put(
                membership, headers=admin, json={"subject": "consumer", "unit_id": add}
            ).raise_for_status()
            navigate(reader, "APIカタログ")
            reader.reload()
            expect(reader.get_by_role("heading", name="APIカタログ", exact=True)).to_be_visible()
            search = reader.get_by_label("キーワードで検索")
            search.fill("在庫")
            search.press("Enter")
            link = reader.get_by_role("table", name="API一覧").get_by_role(
                "link", name="在庫", exact=True
            )
            expect(link).to_have_count(1)
            link.click()
            expect(reader.get_by_role("heading", name="在庫", exact=True)).to_be_visible()
            expect(reader.get_by_role("link", name="利用申請へ進む", exact=True)).to_be_visible()
            capture(reader, f"catalog-matching-audience-{index}", caption + "が開いた商品")

        api.delete(
            membership, headers=admin, params={"subject": "consumer", "unit_id": "catalog-trainee"}
        ).raise_for_status()
        navigate(reader, "APIカタログ")
        reader.reload()
        search = reader.get_by_label("キーワードで検索")
        search.fill("在庫")
        search.press("Enter")
        expect(reader.get_by_text("該当するAPIはありません。", exact=True)).to_be_visible()
        expect(reader.get_by_role("link", name="在庫", exact=True)).to_have_count(0)
        capture(reader, "catalog-no-matching-audience", "選択した公開先には該当しない利用者の検索結果")
    finally:
        reader.close()
    request.node.user_properties.append(
        (
            "finding",
            "子部署、プロジェクト、公開属性への直接所属の各1条件だけで在庫の商品を表示。どの条件にも該当しない場合は候補0件。",
        )
    )


VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で提供者が親部署を公開先に選ぶ。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で提供者が親部署を公開先に選ぶ。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で提供者が親部署を公開先に選ぶ。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で提供者が親部署を公開先に選ぶ。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で提供者が親部署を公開先に選ぶ。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で提供者が親部署を公開先に選ぶ。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_provider_preserves_parent_department_audience(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """提供者が親部署を公開先に選び、再読込後も選択と子孫部署の説明が残る。"""
    api, page, _ = portal_session
    admin, owner = (headers(api, role) for role in ("admin", "provider"))
    for key, name, parent in (
        ("scene-planning", "業務企画部", ""),
        ("scene-promotion", "企画推進課", "scene-planning"),
    ):
        api.put(
            f"/api/workspace/units/{key}",
            headers=admin,
            json={"name": name, "kind": "department", "parent": parent},
        ).raise_for_status()
    asset = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    path = f"/api/apis/{asset}"
    publish_asset(api, path, owner, admin).raise_for_status()
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()

    disclosure = page.get_by_text("公開範囲と承認ルール", exact=True)
    visibility = page.get_by_label("カタログの公開範囲", exact=True)
    departments = page.get_by_role("group", name="公開先部署", exact=True)
    selected = departments.get_by_role("checkbox", name="業務企画部", exact=True)
    child = departments.get_by_role("checkbox", name="企画推進課", exact=True)
    disclosure.click()
    visibility.select_option("restricted")
    selected.check()
    expect(child).not_to_be_checked()
    with page.expect_response(
        lambda response: (
            response.request.method == "PUT" and urlsplit(response.url).path == path + "/policy"
        )
    ) as saved:
        page.get_by_role("button", name="公開・承認条件を保存", exact=True).click()
    assert saved.value.ok
    policy = api.get(path + "/policy", headers=owner).raise_for_status().json()
    assert policy["visibility"] == "restricted"
    assert policy["departments"] == ["scene-planning"]
    assert policy["projects"] == policy["metadata_values"] == []
    expect(page.get_by_text("公開範囲と承認ルールを保存しました", exact=True)).to_be_visible()
    page.reload()
    disclosure.click()
    expect(visibility).to_have_value("restricted")
    expect(selected).to_be_checked()
    expect(child).not_to_be_checked()
    expect(page.get_by_text("部署は子孫部署を含みます。", exact=False)).to_be_visible()
    capture_scene(request.node, page, 445, 0, "provider", selected)
    capture_image(
        request.node,
        f"publication-audience/{width}-{theme}",
        page,
        "saved-parent-department",
        "親部署だけを指定した公開先と子孫部署を含む説明",
    )
