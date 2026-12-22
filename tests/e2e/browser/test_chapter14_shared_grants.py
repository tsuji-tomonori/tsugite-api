"""提供者が本番の共有利用権を区別し、選んだ一件だけを取り消す。"""

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Page, Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, publish
from tests.e2e.browser.test_requirement_flows import portal_session as portal_session
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene

PRODUCT = "配送状況照会API（合成）"
REASON = "移行が完了したため旧プロジェクトの利用を終了"
PROJECTS = (
    ("ch14-logistics", "配送管理プロジェクト", "配送 確認"),
    ("ch14-operations", "運用管理プロジェクト", "運用 確認"),
)


@dataclass(frozen=True)
class ApprovedProject:
    """実際に所属する利用者と、承認した共有利用権の組。"""

    key: str
    name: str
    user: dict[str, str]
    approved: dict[str, Any]
    caller: dict[str, str]
    invocation: str

    @property
    def decision(self) -> str:
        return f"/api/requests/{self.approved['id']}"

    def rights(self, api: httpx.Client) -> dict[str, Any]:
        rows = (
            api.get(
                "/api/requests",
                headers=self.user,
                params={"asset_id": self.approved["asset_id"]},
            )
            .raise_for_status()
            .json()
        )
        assert len(rows) == 1 and rows[0]["id"] == self.approved["id"]
        return rows[0]

    def call(self, api: httpx.Client) -> httpx.Response:
        return api.get(self.invocation, headers=self.caller)


def provision_project(
    api: httpx.Client,
    admin: dict[str, str],
    project: tuple[str, str, str],
    other_key: str,
) -> tuple[str, str, dict[str, str]]:
    key, name, full_name = project
    email = f"{key}@example.test"
    api.put(
        f"/api/workspace/units/{key}", headers=admin, json={"name": name, "kind": "project"}
    ).raise_for_status()
    member = (
        api.post(
            "/api/members", headers=admin, json={"full_name": full_name, "email": email, "project": key}
        )
        .raise_for_status()
        .json()
    )
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": member["subject"], "unit_id": key, "leader": False},
    ).raise_for_status()
    user = headers(api, email)
    actor = api.get("/api/me", headers=user).raise_for_status().json()
    assert actor["subject"] == member["subject"] and key in actor["projects"]
    assert other_key not in actor["projects"] and FORM["owner"] not in actor["owners"]
    assert not any((actor["leads"], actor["admin"], actor["auditor"]))
    return key, name, user


def approve_project(
    api: httpx.Client,
    owner: dict[str, str],
    resource: str,
    asset_id: str,
    project: tuple[str, str, dict[str, str]],
) -> ApprovedProject:
    key, name, user = project
    applied = (
        api.post(
            resource + "/requests",
            headers=user,
            json={
                "project": key,
                "environment": "production",
                "personal": False,
                "reason": "配送状況を照合",
            },
        )
        .raise_for_status()
        .json()
    )
    assert applied["status"] == "pending"
    approved = (
        api.post(
            f"/api/requests/{applied['id']}",
            headers=owner,
            json={"action": "approve", "revision": applied["revision"], "reason": "利用目的を確認"},
        )
        .raise_for_status()
        .json()
    )
    assert (approved["asset_id"], approved["project"], approved["environment"], approved["subject"]) == (
        asset_id,
        key,
        "production",
        None,
    )
    assert approved["status"] == "approved"
    return ApprovedProject(
        key,
        name,
        user,
        approved,
        invocation_headers(api, user, project=key),
        f"/api/invoke/{asset_id}/production/{key}/items",
    )


def prepare_pair(api: httpx.Client) -> tuple[dict[str, str], ApprovedProject, ApprovedProject]:
    admin, owner = (headers(api, role) for role in ("admin", "provider"))
    projects = [
        provision_project(api, admin, project, PROJECTS[1 - index][0])
        for index, project in enumerate(PROJECTS)
    ]
    resource, published = publish(
        api,
        owner,
        {
            **FORM,
            "name": PRODUCT,
            "slug": "chapter14-delivery",
            "offers": {"production": {"route": "provider"}},
        },
    )
    first, second = (
        approve_project(api, owner, resource, published["id"], project) for project in projects
    )
    return owner, first, second


def watch_writes(page: Page) -> list[tuple[str, str, Any]]:
    writes: list[tuple[str, str, Any]] = []

    def record(request: Request) -> None:
        path = urlsplit(request.url).path
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and path.startswith("/api/"):
            writes.append((request.method, path, request.post_data_json))

    page.on("request", record)
    return writes


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で共有利用権の取消対象と結果を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅の暗色で共有利用権の取消対象と結果を確認する。"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("標準幅の明色で共有利用権の取消対象と結果を確認する。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("標準幅の暗色で共有利用権の取消対象と結果を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅の明色で共有利用権の取消対象と結果を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅の暗色で共有利用権の取消対象と結果を確認する。"),
        ),
    ),
)
def test_chapter14_paired_shared_grant_revocation(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """同じ商品・環境でも選んだ共有利用権だけを、確認後に取り消す。"""
    api, page, capture = portal_session
    owner, chosen, neighbor = prepare_pair(api)
    project_pair = (chosen, neighbor)
    before = tuple(project.rights(api) for project in project_pair)
    assert tuple(right["status"] for right in before) == ("approved", "approved")
    assert tuple(project.call(api).status_code for project in project_pair) == (200, 200)

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード", exact=True).select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "利用権限の管理")
    open_comparison = page.locator("#managed-grants-open-comparison")
    writes = watch_writes(page)
    open_comparison.click()
    comparison = page.locator("#managed-grants-comparison")
    expect(comparison.get_by_role("heading", name="共有利用権の比較")).to_be_visible()
    comparison.get_by_role("button", name="通常の一覧に戻る").click()
    expect(comparison).to_be_hidden()
    assert not writes, "[grant-comparison-exit-no-write]"
    open_comparison.click()
    selected_row, neighbor_row = (
        comparison.locator(f'[data-grant-row="{project.approved["id"]}"]') for project in project_pair
    )
    expect(selected_row).to_contain_text(chosen.name)
    expect(neighbor_row).to_contain_text(neighbor.name)
    selected_row.click()
    selection = comparison.locator("#managed-grants-selection")
    for label in (
        chosen.name,
        PRODUCT,
        "本番",
        "プロジェクト全体",
        "承認済みの利用権",
        "この操作の対象外",
        neighbor.name,
    ):
        expect(selection).to_contain_text(label)
    members = comparison.get_by_role("region", name="同じ商品・環境の共有利用権")
    list_bounds, detail_bounds = members.bounding_box(), selection.bounding_box()
    assert list_bounds is not None and detail_bounds is not None
    if width == 390:
        assert list_bounds["y"] + list_bounds["height"] <= detail_bounds["y"]
        assert 0 <= detail_bounds["x"] <= detail_bounds["x"] + detail_bounds["width"] <= width
    else:
        assert list_bounds["x"] + list_bounds["width"] <= detail_bounds["x"]
    capture(page, "grant-pair-selected", "同じ商品の本番共有利用権と取消対象を照合")
    capture_scene(request.node, page, 448, 16.5, "provider", selection)

    launch = selection.locator("#managed-grants-revoke-open")
    modal = page.locator("#managed-grants-revoke-dialog")
    launch.press("Enter")
    expect(modal).to_be_visible()
    expect(modal.get_by_role("heading", name="共有利用権を取り消しますか？")).to_be_visible()
    for label in (chosen.name, PRODUCT, "本番", "プロジェクト全体"):
        expect(modal).to_contain_text(label)
    reason = modal.locator("#managed-grants-revoke-reason")
    confirm = modal.locator("#managed-grants-revoke-confirm")
    expect(reason).to_have_value("")
    expect(reason).to_have_js_property("required", True)
    capture(page, "grant-pair-confirmation", "共有利用権の範囲と取消理由を確定前に確認")
    capture_scene(request.node, page, 448, 20.5, "provider", modal)
    confirm.click()
    expect(modal).to_be_visible()
    assert not writes, "[grant-empty-reason-no-write]"
    reason.fill(REASON)
    modal.locator("#managed-grants-revoke-back").click()
    expect(modal).to_be_hidden()
    expect(launch).to_be_focused()
    assert not writes, "[grant-cancel-no-write]"
    assert tuple(project.rights(api) for project in project_pair) == before
    assert tuple(project.call(api).status_code for project in project_pair) == (200, 200)

    launch.click()
    expect(modal).to_be_visible()
    reason.fill(REASON)
    with page.expect_response(
        lambda response: (
            response.request.method == "POST" and urlsplit(response.url).path == chosen.decision
        )
    ) as response:
        confirm.click()
    assert response.value.ok
    assert response.value.json()["status"] == "revoked"
    expect(modal).to_be_hidden()
    receipt = comparison.locator("#managed-grants-receipt")
    expect(receipt).to_have_text("選択した共有利用権を取り消しました。")
    expect(selection).to_contain_text("取消済み")
    expect(selection).to_contain_text(chosen.name)
    neighbor_status = comparison.get_by_role("listitem").filter(
        has=page.get_by_text(neighbor.name, exact=True)
    )
    expect(neighbor_status).to_contain_text(neighbor.name)
    expect(neighbor_status).to_contain_text("承認済みの利用権")
    capture(page, "grant-pair-revoked", "選んだ利用権だけが取消済みになり、別の共有利用権は残る")
    capture_scene(request.node, page, 448, 24.5, "provider", selection)
    assert writes == [
        (
            "POST",
            chosen.decision,
            {"action": "revoke", "revision": before[0]["revision"], "reason": REASON},
        )
    ], "[grant-confirm-one-write]"
    assert chosen.rights(api)["status"] == "revoked"
    assert chosen.rights(api)["decision_reason"] == REASON
    assert neighbor.rights(api) == before[1], "[grant-neighbor-unchanged]"
    managed = api.get("/api/managed-grants", headers=owner).raise_for_status().json()
    assert {row["id"] for row in managed} & {right["id"] for right in before} == {before[1]["id"]}
    denied, allowed = (project.call(api) for project in project_pair)
    assert denied.status_code == 403 and denied.json() == {
        "detail": "この環境での利用が許可されていません"
    }
    assert allowed.status_code == 200
