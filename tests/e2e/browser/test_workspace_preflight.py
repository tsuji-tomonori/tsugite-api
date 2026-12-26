"""移管・廃止を確定する前に実際の対象を確認し、中止と既存の確定を区別する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Request, expect

from tests.e2e.browser.test_layout import assert_action_spacing
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.e2e.browser.test_workspace_console import open_form
from tests.e2e.browser.test_workspace_summary import VIEWS, portal_session
from tests.support.catalog import approved, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene

__all__ = ["portal_session"]


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_workspace_lifecycle_previews(
    portal_session: PortalSession, width: int, theme: str, request: pytest.FixtureRequest
) -> None:
    """合成組織の停止中拒否、取消無変更、選んだ後継への移管後の呼び出しを確認する。"""
    api, page, capture = portal_session
    admin, owner, user = (headers(api, name) for name in ("admin", "provider", "consumer"))
    source, target, stopped, unused = "finance", "new-finance", "stop-finance", "empty-finance"
    units = "/api/workspace/units/"
    for key, name in ((target, "移管先確認"), (stopped, "停止先確認"), (unused, "廃止前確認")):
        api.put(units + key, headers=admin, json={"kind": "project", "name": name}).raise_for_status()
    api.put(
        units + stopped + "/state",
        headers=admin,
        json={"stopped": True, "stop_reason": "合成の保守作業"},
    ).raise_for_status()
    asset, _, old_url = approved(api, owner, user)
    token = invocation_headers(api, user)
    expected_body = api.get(old_url, headers=token).raise_for_status().json()
    original = api.get("/api/workspace", headers=admin).raise_for_status().json()
    original_right = (
        api.get("/api/requests", params={"asset_id": asset}, headers=user).raise_for_status().json()
    )

    page.set_viewport_size({"width": width, "height": 950})
    with page.expect_response(
        lambda response: response.ok and urlsplit(response.url).path == "/api/me"
    ) as identity:
        open_portal(api, page, "管理者")
    assert identity.value.json()["admin"] is True
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "プロジェクト")
    page.get_by_role("link", name=source, exact=True).click()
    open_form(page, "移管・削除")
    if width == 390:
        assert_action_spacing(page)

    writes: list[tuple[str, str]] = []

    def watch(request: Request) -> None:
        path = urlsplit(request.url).path
        if path.startswith("/api/") and request.method in {"DELETE", "POST", "PUT", "PATCH"}:
            writes.append((request.method, path))

    page.on("request", watch)
    region = page.get_by_role("region", name="移管・廃止の事前確認")
    selector = page.get_by_label("移管先", exact=True)
    preview_transfer = region.get_by_role("button", name="移管の影響を確認", exact=True)
    preview_delete = region.get_by_role("button", name="削除できるか確認", exact=True)
    close = region.get_by_role("button", name="確認を閉じる", exact=True)

    selector.select_option(stopped)
    with page.expect_response(
        lambda response: urlsplit(response.url).path == units + source + "/lifecycle-preview"
    ) as stopped_preview:
        preview_transfer.click()
    assert stopped_preview.value.ok
    stop_data = stopped_preview.value.json()
    assert stop_data["source"] == source and stop_data["destination"] == stopped
    assert stop_data["impacts"]["approved_grants"] == 1
    result = region.get_by_role("group", name="確認結果", exact=True)
    expect(result).to_be_focused()
    expect(result).to_be_in_viewport()
    expect(result.get_by_text("移管先：停止先確認", exact=True)).to_be_visible()
    expect(region.get_by_text("利用停止中の組織は移管できません", exact=True)).to_be_visible()
    capture(page, "workspace-preview-stopped", "停止中の後継は移管できず、確定前に理由を示す")
    close.click()
    expect(region.get_by_text("移管先：停止先確認", exact=True)).to_have_count(0)
    expect(selector).to_have_value(stopped)
    expect(preview_delete).to_be_visible()

    with page.expect_response(
        lambda response: urlsplit(response.url).path == units + source + "/lifecycle-preview"
    ) as delete_preview:
        preview_delete.click()
    assert delete_preview.value.ok
    deletion = delete_preview.value.json()
    assert deletion["source"] == source and deletion["destination"] is None
    assert deletion["impacts"]["connection_settings"] >= 1
    assert deletion["impacts"]["approved_grants"] == 1
    expect(
        region.get_by_text("削除を妨げる直接所属者（内部記録による既存判定）", exact=True)
    ).to_be_visible()
    expect(
        region.get_by_text("接続設定のあるプロジェクトです。移管先を選択してください", exact=True)
    ).to_be_visible()
    capture(page, "workspace-preview-delete-blocked", "利用権・接続設定は削除する前に確認できる")
    close.click()
    assert writes == []
    assert api.get("/api/workspace", headers=admin).raise_for_status().json() == original

    selector.select_option(target)
    page.route(
        "**/workspace/units/finance/lifecycle-preview?*",
        lambda route: route.fulfill(status=503, json={"detail": "合成の一時停止"}),
        times=1,
    )
    preview_transfer.click()
    expect(region.get_by_role("alert")).to_contain_text("影響を取得できませんでした。")
    expect(region.locator("dl")).to_have_count(0)
    expect(selector).to_have_value(target)
    assert writes == []
    with page.expect_response(
        lambda response: urlsplit(response.url).path == units + source + "/lifecycle-preview"
    ) as transfer_preview:
        preview_transfer.click()
    assert transfer_preview.value.ok
    transfer_data = transfer_preview.value.json()
    assert transfer_data["source"] == source and transfer_data["destination"] == target
    assert transfer_data["blockers"] == [] and transfer_data["impacts"]["approved_grants"] == 1
    expect(region.get_by_text("移管先：移管先確認", exact=True)).to_be_visible()
    expect(selector).to_have_value(target)
    selector.scroll_into_view_if_needed()
    expect(selector).to_be_in_viewport()
    capture_scene(request.node, page, 452, 12, "admin", selector)
    capture(
        page, "workspace-preview-transfer", "同じ商品・利用先の公開済み利用権を移管する前に対象を確認"
    )
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    assert writes == []
    opener = page.get_by_role("button", name="プロジェクトを移管", exact=True)
    opener.press("Enter")
    confirm = page.get_by_role("dialog", name="プロジェクトの移管を確認")
    expect(confirm).to_contain_text("外部の所属は未確認")
    projected = transfer_data["projected_internal_member_count"]
    expect(confirm).to_contain_text(f"内部記録）：{projected}人")
    expect(confirm).to_contain_text(target)
    assert writes == []
    capture_scene(request.node, page, 452, 16, "admin", confirm)
    capture(page, "workspace-transfer-confirm", "確定前の移管先と見込み")
    confirm.get_by_role("button", name="キャンセル", exact=True).press("Enter")
    expect(opener).to_be_focused()
    assert writes == []
    opener.press("Enter")
    with page.expect_response(
        lambda response: (
            response.request.method == "POST"
            and urlsplit(response.url).path == units + source + "/transfer"
        )
    ) as transfer:
        confirm.get_by_role("button", name="移管する", exact=True).press("Enter")
    assert transfer.value.ok and transfer.value.json()["removed"]
    receipt = transfer.value.json()["receipt"]
    assert receipt == {
        "source": source,
        "destination": target,
        "internal_members": projected,
        "moved_products": 0,
        "moved_approved_grants": 1,
    }
    expect(page.get_by_role("heading", name="移管先確認", exact=True)).to_be_visible()
    committed = page.get_by_role("region", name="確定した移管結果")
    expect(committed, "[confirmed-transfer-summary]").to_contain_text("移管した承認済み利用権：1件")
    capture_scene(request.node, page, 452, 20, "admin", committed)
    capture(page, "workspace-transfer-committed", "実際に確定した移管結果")
    updated_right = (
        api.get("/api/requests", params={"asset_id": asset}, headers=user).raise_for_status().json()
    )
    assert [(record["project"], record["status"]) for record in updated_right] == [(target, "approved")]
    assert updated_right[0]["reason"] == original_right[0]["reason"]
    new_token = invocation_headers(api, user, project=target)
    for route in (old_url, old_url.replace("/finance/", f"/{target}/")):
        assert api.get(route, headers=new_token).raise_for_status().json() == {
            **expected_body,
            "project": target,
        }

    navigate(page, "プロジェクト")
    page.get_by_role("link", name="廃止前確認", exact=True).click()
    open_form(page, "移管・削除")
    with page.expect_response(
        lambda response: (
            response.request.method == "GET"
            and urlsplit(response.url).path == units + unused + "/lifecycle-preview"
        )
    ) as unused_preview:
        preview_delete.click()
    assert unused_preview.value.ok
    unused_data = unused_preview.value.json()
    assert (unused_data["source"], unused_data["destination"]) == (unused, None)
    assert unused_data["source_member_count"] == 0 and unused_data["blockers"] == []
    assert all(
        unused_data["impacts"][category] == 0
        for category in (
            "memberships",
            "child_units",
            "approved_grants",
            "products",
            "connection_settings",
        )
    )
    expect(region.get_by_text("削除対象：廃止前確認", exact=True)).to_be_visible()
    expect(region.get_by_text("現在の直接所属：0人", exact=True)).to_be_visible()
    expect(region.get_by_text("確認時点で阻害理由はありません。", exact=True)).to_be_visible()
    impacts = region.locator("#unit-lifecycle-result")
    impacts.scroll_into_view_if_needed()
    expect(impacts).to_be_in_viewport()
    capture_scene(request.node, page, 452, 25, "admin", impacts)

    page.get_by_role("button", name="プロジェクトを削除", exact=True).click()
    dialog = page.get_by_role("dialog", name="プロジェクトの廃止を確認", exact=True)
    expect(dialog.get_by_text("削除対象：廃止前確認（empty-finance）", exact=True)).to_be_visible()
    dialog.get_by_role("button", name="キャンセル", exact=True).click()
    expect(dialog).to_be_hidden()
    expect(page.get_by_role("heading", name="廃止前確認", exact=True)).to_be_visible()
    assert writes == [("POST", units + source + "/transfer")]
    capture(page, "workspace-preview-delete-cancelled", "未使用の組織でも確定前に取り消せば変更しない")
    page.get_by_role("button", name="プロジェクトを削除", exact=True).press("Enter")
    with page.expect_response(
        lambda response: (
            response.request.method == "DELETE" and urlsplit(response.url).path == units + unused
        )
    ) as deleted:
        dialog.get_by_role("button", name="削除する", exact=True).press("Enter")
    assert deleted.value.ok
    expect(page.get_by_role("heading", name="移管先確認", exact=True)).to_be_visible()
    expect(committed).to_contain_text("移管した承認済み利用権：1件")
    updated = api.get("/api/workspace", headers=admin).raise_for_status().json()
    assert {row["id"] for row in updated["units"]} == {
        row["id"] for row in original["units"] if row["id"] not in {source, unused}
    }
    assert writes == [("POST", units + source + "/transfer"), ("DELETE", units + unused)]
    capture_scene(request.node, page, 452, 33, "admin", committed)
    capture(page, "workspace-transfer-recipient-return", "別組織の廃止後も存続する移管先")


@pytest.mark.parametrize(
    ("kind", "menu", "label"),
    (
        pytest.param(
            "department",
            "部署",
            "部署",
            id="department",
            marks=pytest.mark.case_detail("320pxで部署の事前確認と確定を分離する。"),
        ),
        pytest.param(
            "project",
            "プロジェクト",
            "プロジェクト",
            id="project",
            marks=pytest.mark.case_detail("320pxでプロジェクトの事前確認と確定を分離する。"),
        ),
    ),
)
def test_workspace_preview_actions_stay_separated(
    portal_session: PortalSession, kind: str, menu: str, label: str
) -> None:
    """320pxでも確認と確定のボタンが接触せず、キーボードで確認に移動できる。"""
    api, page, capture = portal_session
    api.put(
        "/api/workspace/units/spacing-check",
        headers=headers(api, "admin"),
        json={"kind": kind, "name": "配置確認"},
    ).raise_for_status()
    page.set_viewport_size({"width": 320, "height": 900})
    open_portal(api, page, "管理者")
    navigate(page, menu)
    page.get_by_role("link", name="配置確認", exact=True).click()
    open_form(page, "移管・削除")
    preview = page.get_by_role("button", name="削除できるか確認", exact=True)
    confirm = page.get_by_role("button", name=label + "を移管", exact=True)
    expect(preview).to_be_visible()
    expect(confirm).to_be_visible()
    assert_action_spacing(page)
    preview.focus()
    expect(preview).to_be_focused()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")

    capture(page, "workspace-preview-spacing", "幅320pxで事前確認と確定の操作が接触しない")
