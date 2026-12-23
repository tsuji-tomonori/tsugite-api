"""API商品の環境ごとに設定した利用の審査順が保存され、申請時の判断に使われることを確かめる。"""

from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Locator, Page, Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import FORM, headers, invocation_headers, publish_asset
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]


def test_provider_keeps_distinct_review_routes(portal_session: PortalSession) -> None:
    """提供者が検証の自動承認と本番の二段階の承認順を保存し、両環境の申請結果が分かれる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    asset = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    path = "/api/apis/" + asset["id"]
    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    edit = page.get_by_role("button", name="内容を編集", exact=True)
    edit.click()
    page.locator("#approval-summary").click()
    sandbox = page.locator("#conditions-sandbox")
    production = page.locator("#conditions-production")
    sandbox.get_by_text("基本版（検証）の利用・承認条件", exact=True).click()
    sandbox.get_by_label("承認フロー", exact=True).select_option("auto")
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
        save.click()
    assert update.value.ok
    offers = api.get(path, headers=owner).raise_for_status().json()["offers"]
    assert offers["sandbox"]["route"] == "auto"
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
    submissions = {
        env: api.post(
            path + "/requests",
            headers=user,
            json={"environment": env, "project": "finance", "reason": "棚卸試験"},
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


def assign_review_department(
    api: httpx.Client, admin: dict[str, str], leader: dict[str, str], applicant: dict[str, str]
) -> None:
    """申請者と別人のリーダーを同じ合成部署に登録する。"""
    dept = "inventory-review"
    api.put(
        f"/api/workspace/units/{dept}", headers=admin, json={"name": "在庫管理部", "kind": "department"}
    ).raise_for_status()
    for actor, is_leader in ((leader, True), (applicant, False)):
        subject = api.get("/api/me", headers=actor).raise_for_status().json()["subject"]
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": dept, "leader": is_leader},
        ).raise_for_status()


def sandbox_approval_field(page: Page) -> Locator:
    """商品詳細から検証環境の承認フロー編集欄へ進む。"""
    page.get_by_role("button", name="内容を編集", exact=True).click()
    page.locator("#approval-summary").click()
    sandbox = page.locator("#conditions-sandbox")
    sandbox.get_by_text("基本版（検証）の利用・承認条件", exact=True).click()
    return sandbox.get_by_label("承認フロー", exact=True)


def check_department_then_provider(
    api: httpx.Client, path: str, owner: dict[str, str], leader: dict[str, str], user: dict[str, str]
) -> None:
    """同じ申請で部署、提供者の順に確定し、最終承認後だけ対象環境を呼び出せる。"""
    publish_asset(api, path, owner).raise_for_status()
    asset = api.get(path, headers=user).raise_for_status().json()
    row = (
        api.post(
            path + "/requests",
            headers=user,
            json={
                "environment": "sandbox",
                "project": "finance",
                "reason": "棚卸し試験",
                "offer_version": asset["offers"]["sandbox"]["version"],
            },
        )
        .raise_for_status()
        .json()
    )
    assert (row["asset_id"], row["environment"]) == (asset["id"], "sandbox")
    assert (row["status"], row["stage"]) == ("pending", "department"), "[usage-review-department-first]"
    decision_path = "/api/requests/" + row["id"]
    call = invocation_headers(api, user)
    invoke = f"/api/invoke/{asset['id']}/sandbox/finance/items"

    def decide(actor: dict[str, str], revision: int, reason: str) -> httpx.Response:
        return api.post(
            decision_path,
            headers=actor,
            json={"action": "approve", "revision": revision, "reason": reason},
        )

    assert api.get(invoke, headers=call).status_code == 403
    assert decide(user, row["revision"], "申請者本人").status_code == 403
    assert decide(owner, row["revision"], "提供者の先行承認").status_code == 403
    first = decide(leader, row["revision"], "在庫管理部確認済み").raise_for_status().json()
    assert (first["id"], first["status"], first["stage"]) == (row["id"], "pending", "provider")
    assert api.get(invoke, headers=call).status_code == 403
    assert decide(leader, first["revision"], "部署からの再承認").status_code == 403
    final = decide(owner, first["revision"], "提供を承認").raise_for_status().json()
    assert (final["id"], final["status"], final["stage"]) == (row["id"], "approved", None)
    assert api.get(invoke, headers=call).raise_for_status().json()["project"] == "finance"
    assert api.get(invoke.replace("/sandbox/", "/production/"), headers=call).status_code == 403


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            width,
            theme,
            id=case,
            marks=pytest.mark.case_detail(f"幅{width}pxの{theme}で検証環境の部署・提供者審査を選ぶ"),
        )
        for case, width, theme in DEFAULT_CAPTURE_CASES
    ],
)
def test_provider_previews_department_then_provider(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """提供者が検証の承認順を未保存で確認し、保存後に部署リーダーから提供者へ順に審査する。"""
    api, page, capture = portal_session
    admin, owner, leader, applicant = (
        headers(api, role) for role in ("admin", "provider", "auditor", "consumer")
    )
    assign_review_department(api, admin, leader, applicant)
    asset = (
        api.post(
            "/api/apis",
            headers=owner,
            json={
                **FORM,
                "offers": {
                    "sandbox": {"route": "provider"},
                    "production": {"route": "auto", "instructions": "本番の既存手順に従ってください。"},
                },
            },
        )
        .raise_for_status()
        .json()
    )
    path = "/api/apis/" + asset["id"]
    before = api.get(path, headers=owner).raise_for_status().json()

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    approval = sandbox_approval_field(page)
    expect(approval).to_have_value("provider")
    observed: list[str] = []

    def record(req: Request) -> None:
        if req.method != "GET" and urlsplit(req.url).path == path:
            observed.append(req.method)

    page.on("request", record)
    approval.press("ArrowDown")
    expect(approval).to_be_focused()
    expect(approval).to_have_value("department_provider")
    expect(approval.locator("option:checked")).to_have_text("所属部署が承認 → 提供者が承認")
    assert observed == []
    unsaved = api.get(path, headers=owner).raise_for_status().json()
    assert (unsaved["revision"], unsaved["offers"]) == (before["revision"], before["offers"])
    if width == 390:
        assert page.evaluate("document.documentElement.scrollWidth === 390 && innerWidth === 390")
    capture_scene(request.node, page, 445, 13, "provider", approval)
    capture(page, "department-provider-before-save", "検証で部署承認の次に提供者審査を選んだ未保存状態")

    page.once("dialog", lambda confirm: confirm.accept())
    with page.expect_response(
        lambda res: res.request.method == "PUT" and urlsplit(res.url).path == path
    ) as result:
        page.get_by_role("button", name="変更を保存", exact=True).press("Enter")
    assert result.value.ok
    assert observed == ["PUT"]
    page.remove_listener("request", record)
    persisted = api.get(path, headers=owner).raise_for_status().json()
    assert persisted["offers"]["sandbox"]["route"] == "department_provider", (
        "[usage-review-department-route-saved]"
    )
    assert persisted["revision"] != before["revision"]
    production_before, production_after = (row["offers"]["production"] for row in (before, persisted))
    # version は環境別の値でなく商品全体の改訂番号。
    assert production_before | {"version": production_after["version"]} == production_after
    page.reload()
    expect(sandbox_approval_field(page)).to_have_value("department_provider")
    check_department_then_provider(api, path, owner, leader, applicant)
