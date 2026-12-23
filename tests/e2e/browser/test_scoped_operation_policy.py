"""同じ商品・環境を利用する二つのプロジェクトで、本人の操作制限を混同しない。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, invocation_headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "mode"),
    [
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail(
                "狭幅の明色で同じ環境の共有利用先ごとに本人の許可操作を確認する。"
            ),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail(
                "狭幅の暗色で同じ環境の共有利用先ごとに本人の許可操作を確認する。"
            ),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail(
                "標準幅の明色で同じ環境の共有利用先ごとに本人の許可操作を確認する。"
            ),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail(
                "標準幅の暗色で同じ環境の共有利用先ごとに本人の許可操作を確認する。"
            ),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail(
                "広幅の明色で同じ環境の共有利用先ごとに本人の許可操作を確認する。"
            ),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail(
                "広幅の暗色で同じ環境の共有利用先ごとに本人の許可操作を確認する。"
            ),
        ),
    ],
)
def test_provider_restricts_one_shared_project_operation(
    portal_session: PortalSession, width: int, mode: str, request: pytest.FixtureRequest
) -> None:
    """本人の3操作から1操作だけを外し、他の2操作と別プロジェクトをそのまま使える。"""
    api, page, capture = portal_session
    owner, consumer, admin = (headers(api, role) for role in ("provider", "consumer", "admin"))
    other = "warehouse-operations"
    api.put(
        "/api/workspace/units/" + other,
        headers=admin,
        json={"kind": "project", "name": "倉庫運用"},
    ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": other, "subject": "consumer", "title": "担当"},
    ).raise_for_status()
    consumer = headers(api, "consumer")
    routes = ("/items", "/warehouses", "/low-stock")
    spec = {**FORM["spec"], "paths": {path: FORM["spec"]["paths"]["/items"] for path in routes}}
    name = "利用先別の在庫照会"
    item = (
        api.post("/api/apis", headers=owner, json={**FORM, "name": name, "spec": spec})
        .raise_for_status()
        .json()
    )
    product = "/api/apis/" + item["id"]
    publish_asset(api, product, owner).raise_for_status()
    projects = ("finance", other)
    keys = {}
    for project in projects:
        grant = (
            api.post(
                product + "/requests",
                headers=consumer,
                json={"project": project, "environment": "production", "reason": "合成在庫確認"},
            )
            .raise_for_status()
            .json()
        )
        api.post(
            "/api/requests/" + grant["id"],
            headers=owner,
            json={"action": "approve", "reason": "合成在庫確認", "revision": grant["revision"]},
        ).raise_for_status()
        keys[project] = invocation_headers(api, consumer, project=project)

    def outcomes(project):
        return [
            api.get(
                f"/api/invoke/{FORM['slug']}/production/{project}{path}",
                headers=keys[project],
            ).status_code
            for path in routes
        ]

    assert {project: outcomes(project) for project in projects} == {
        "finance": [200, 200, 200],
        other: [200, 200, 200],
    }
    writes = []
    policy_path = product + "/operation-policy"
    page.on(
        "request",
        lambda event: (
            writes.append(event.post_data_json)
            if event.method == "PUT" and urlsplit(event.url).path == policy_path
            else None
        ),
    )
    page.set_viewport_size({"width": width, "height": 920})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "提供するAPI")
    page.get_by_role("link", name=name, exact=True).click()
    summary = page.get_by_text("利用者ごとの操作権限", exact=True)
    summary.press("Enter")
    scope = page.get_by_label("適用範囲", exact=True)
    expect(scope.locator("option[value='finance/production']")).to_have_count(1)
    expect(scope.locator(f"option[value='{other}/production']")).to_have_count(1)
    scope.select_option("finance/production")
    page.get_by_role("button", name="範囲の権限を開く").press("Enter")
    if not scope.is_visible():
        summary.press("Enter")
    expect(page.get_by_text("選択中：finance · 本番", exact=True)).to_be_visible()
    paired = page.get_by_role("region", name="承認済み共有利用先")
    expect(paired.get_by_role("listitem")).to_have_text(["finance", other])
    capture_scene(request.node, page, 448, 9, "provider", paired)
    capture(page, "scoped-project-selected", "本番の承認済み利用先から対象だけを選択")
    person = page.get_by_label("対象の利用者", exact=True)
    person.select_option("consumer")
    page.get_by_role("button", name="権限を表示").press("Enter")
    removed = page.get_by_role("checkbox", name="GET /warehouses", exact=True)
    expect(removed).to_be_checked()
    removed.uncheck()
    for path in ("/items", "/low-stock"):
        expect(page.get_by_role("checkbox", name="GET " + path, exact=True)).to_be_checked()
    assert writes == []
    with page.expect_response(
        lambda response: response.request.method == "PUT" and urlsplit(response.url).path == policy_path
    ) as saved:
        page.get_by_role("button", name="選んだ操作を保存", exact=True).press("Enter")
    assert saved.value.ok
    assert writes == [
        {
            "subject": "consumer",
            "project": "finance",
            "environment": "production",
            "operations": ["GET /items", "GET /low-stock"],
        }
    ]
    assert (
        repr(
            api.get(policy_path, headers=owner, params={"project": other, "environment": "production"})
            .raise_for_status()
            .json()["permissions"]
        )
        == "{}"
    )
    expect(page.get_by_text("現在の設定　個別設定 · 2 操作を許可", exact=True)).to_be_visible()
    expect(removed).not_to_be_checked()
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture_scene(request.node, page, 448, 13, "provider", removed.locator("../.."))
    capture(page, "scoped-one-operation-removed", "本番の対象本人から選んだ1操作だけを外した保存結果")
    assert outcomes("finance") == [200, 403, 200]
    assert outcomes(other) == [200, 200, 200]
