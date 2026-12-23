"""同じ管理者・対象プロジェクトの廃止前確認を、読み取りと確定を区別して検証する。"""

from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal
from tests.e2e.browser.test_workspace_console import open_form
from tests.e2e.browser.test_workspace_summary import VIEWS, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene

__all__ = ["portal_session"]

CATEGORIES = (
    "削除を妨げる直接所属者（内部記録による既存判定）",
    "直下の組織",
    "API商品",
    "承認経路",
    "承認待ちの申請",
    "承認済みの利用権",
    "未失効の認証情報",
    "接続設定がある組織",
    "監視設定",
    "組織のトークン上限設定",
)


def assert_dialog_fits(dialog: Locator, *, include_impacts: bool = True) -> None:
    """文書の幅だけでなく、内側のスクロールで隠れた確認情報やボタンを検出する。"""
    clipped = dialog.evaluate(
        """(dialog, includeImpacts) => {
        const clipped = [];
        for (const item of dialog.querySelectorAll("h3, p, dt, dd, button")) {
            if (!includeImpacts && item.closest(".project-retirement-impacts")) continue;
            const r = item.getBoundingClientRect();
            const edges = {left: 0, top: 0, right: innerWidth, bottom: innerHeight};
            for (let ancestor = item.parentElement; ancestor; ancestor = ancestor.parentElement) {
                const box = ancestor.getBoundingClientRect();
                const style = getComputedStyle(ancestor);
                const left = box.left + ancestor.clientLeft;
                const top = box.top + ancestor.clientTop;
                if (ancestor === dialog || style.overflowX !== "visible") {
                    edges.left = Math.max(edges.left, left);
                    edges.right = Math.min(edges.right, left + ancestor.clientWidth);
                }
                if (ancestor === dialog || style.overflowY !== "visible") {
                    edges.top = Math.max(edges.top, top);
                    edges.bottom = Math.min(edges.bottom, top + ancestor.clientHeight);
                }
                if (ancestor === dialog) break;
            }
            if (!r.width || !r.height || r.left < edges.left - 1 || r.right > edges.right + 1 ||
                r.top < edges.top - 1 || r.bottom > edges.bottom + 1) {
                clipped.push(item.textContent.trim());
            }
        }
        return clipped;
    }""",
        include_impacts,
    )
    assert not clipped, f"[project-retirement-visible-together] {clipped}"


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_admin_confirms_project_retirement(
    portal_session: PortalSession, width: int, theme: str, request: pytest.FixtureRequest
) -> None:
    """読取済み内訳と識別子の注意を表示し、取消0・確定1・既存の依存拒否を照合する。"""
    api, page, _ = portal_session
    admin, consumer = (headers(api, name) for name in ("admin", "consumer"))
    target, protected = "retire-unused", "retire-protected"
    units = "/api/workspace/units/"
    for key, name in ((target, "旧プロジェクト"), (protected, "継続プロジェクト")):
        api.put(units + key, headers=admin, json={"kind": "project", "name": name}).raise_for_status()
    subject = api.get("/api/me", headers=consumer).raise_for_status().json()["subject"]
    api.put(
        "/api/workspace/memberships", headers=admin, json={"subject": subject, "unit_id": protected}
    ).raise_for_status()

    def current_units() -> dict[str, dict[str, object]]:
        workspace = api.get("/api/workspace", headers=admin).raise_for_status().json()
        return {unit["id"]: unit for unit in workspace["units"]}

    before = current_units()
    writes: list[tuple[str, str]] = []

    def watch(outgoing: Request) -> None:
        path = urlsplit(outgoing.url).path
        if path.startswith("/api/") and outgoing.method in {"DELETE", "POST", "PUT", "PATCH"}:
            writes.append((outgoing.method, path))

    page.set_viewport_size({"width": width, "height": 950})
    with page.expect_response(
        lambda response: response.ok and urlsplit(response.url).path == "/api/me"
    ) as me:
        open_portal(api, page, "管理者")
    assert me.value.json()["admin"] is True
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "プロジェクト")
    page.get_by_role("link", name="旧プロジェクト", exact=True).click()
    open_form(page, "移管・削除")
    page.on("request", watch)

    trigger = page.get_by_role("button", name="プロジェクトを削除", exact=True)
    dialog = page.get_by_role("dialog", name="プロジェクトの廃止を確認", exact=True)
    confirm = dialog.get_by_role("button", name="削除する", exact=True)
    cancel = dialog.get_by_role("button", name="キャンセル", exact=True)
    preflight_path = units + target + "/lifecycle-preview"
    with page.expect_response(
        lambda response: (
            response.request.method == "GET" and urlsplit(response.url).path == preflight_path
        )
    ) as observed:
        trigger.press("Enter")
    assert observed.value.ok
    preview = observed.value.json()
    assert (preview["source"], preview["destination"]) == (target, None)
    assert preview["source_member_count"] == 0 and preview["blockers"] == []
    assert all(value == 0 for value in preview["impacts"].values())
    expect(dialog.get_by_text("削除対象：旧プロジェクト（retire-unused）", exact=True)).to_be_visible()
    expect(dialog.get_by_text("現在の直接所属：0人", exact=True)).to_be_visible()
    expect(dialog.get_by_text("確認時点で阻害理由はありません。", exact=True)).to_be_visible()
    expect(
        dialog.get_by_text("廃止した識別子は再使用できません。", exact=False),
        "[project-retirement-identifier-warning]",
    ).to_be_visible()
    assert dialog.locator("dt").all_text_contents() == list(CATEGORIES)
    assert dialog.locator("dd").all_text_contents() == ["0件"] * len(CATEGORIES)
    expect(cancel).to_be_focused()
    expect(confirm).to_be_in_viewport()
    expect(cancel).to_be_in_viewport()
    assert dialog.evaluate(
        """el => {
            const r = el.getBoundingClientRect();
            return r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight;
        }"""
    )
    assert_dialog_fits(dialog)
    if width == 390:
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        assert_dialog_fits(dialog)
    assert writes == [] and current_units() == before
    capture_image(
        request.node,
        request.node.name,
        page,
        "workspace-project-retirement-confirmation",
        "未使用プロジェクトの廃止対象、影響件数と識別子の注意を同じ確認に表示",
    )
    capture_scene(request.node, page, 452, 29, "admin", dialog)
    if width == 390:
        # 短い画面でも対象・注意を失わず、10分類の内訳を選んでキーボードで読める。
        page.set_viewport_size({"width": width, "height": 480})
        assert_dialog_fits(dialog, include_impacts=False)
        # 字間の差や文言の折り返しで外側の説明が高くなっても、操作を隠さない。
        spacing = page.add_style_tag(content="#project-retirement-dialog > p { line-height: 2; }")
        assert_dialog_fits(dialog, include_impacts=False)
        assert dialog.evaluate("el => el.scrollHeight <= el.clientHeight + 1")
        details = dialog.get_by_role("region", name="廃止の影響内訳", exact=True)
        page.keyboard.press("Shift+Tab")
        expect(details).to_be_focused()
        assert details.evaluate("el => el.scrollHeight > el.clientHeight")
        details.press("End")
        page.wait_for_function(
            """() => {
                const el = document.querySelector('#project-retirement-dialog .project-retirement-impacts');
                return el && el.scrollTop > 0 && el.scrollTop + el.clientHeight >= el.scrollHeight - 2;
            }"""
        )
        details.press("Home")
        page.wait_for_function(
            """() => {
                const el = document.querySelector('#project-retirement-dialog .project-retirement-impacts');
                return el && el.scrollTop <= 1;
            }"""
        )
        page.keyboard.press("Tab")
        expect(cancel).to_be_focused()
        spacing.evaluate("el => el.remove()")
        page.set_viewport_size({"width": width, "height": 844})
        assert_dialog_fits(dialog)
    cancel.press("Enter")
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()
    assert writes == [] and current_units() == before, "[project-retirement-cancel-no-write]"

    # 直前の既知の0人があっても、再取得の失敗を0人・0件として扱わない。
    page.route("**" + preflight_path, lambda route: route.fulfill(status=503, json={}), times=1)
    trigger.press("Enter")
    expect(dialog.get_by_text("現在の直接所属：未確認", exact=True)).to_be_visible()
    expect(dialog.get_by_text("影響件数：未確認", exact=False)).to_be_visible()
    expect(dialog.locator("dl")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden()
    expect(trigger).to_be_focused()
    assert writes == [] and current_units() == before

    trigger.press("Enter")
    expect(dialog.get_by_text("現在の直接所属：0人", exact=True)).to_be_visible()
    with page.expect_response(
        lambda response: (
            response.request.method == "DELETE" and urlsplit(response.url).path == units + target
        )
    ) as removed:
        confirm.press("Enter")
    assert removed.value.ok and removed.value.json()["removed"] is True
    expect(page.get_by_role("status").filter(has_text="プロジェクトを削除しました")).to_be_visible()
    expect(page.get_by_role("link", name="旧プロジェクト", exact=True)).to_have_count(0)
    assert writes == [("DELETE", units + target)]
    after = {key: unit for key, unit in before.items() if key != target}
    assert current_units() == after

    page.get_by_role("link", name="継続プロジェクト", exact=True).click()
    open_form(page, "移管・削除")
    trigger.click()
    blocker = "所属者がいます。所属を解除するか移管先を選択してください"
    expect(dialog.get_by_text(blocker, exact=True)).to_be_visible()
    with page.expect_response(
        lambda response: (
            response.request.method == "DELETE" and urlsplit(response.url).path == units + protected
        )
    ) as refused:
        confirm.click()
    assert refused.value.status == 409 and refused.value.json()["detail"] == blocker
    expect(page.get_by_role("alert").filter(has_text=blocker)).to_be_visible()
    assert writes == [("DELETE", units + target), ("DELETE", units + protected)]
    assert current_units() == after
