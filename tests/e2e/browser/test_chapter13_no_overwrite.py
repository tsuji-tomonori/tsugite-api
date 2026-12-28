"""公開旧版に仕様変更を上書きしないまま、新版の準備を開く。"""

import json
from copy import deepcopy
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Dialog, Request, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES
from tests.support.video import detail as video_detail

__all__ = ["portal_session"]


@pytest.mark.parametrize(
    ("width", "theme"),
    [
        pytest.param(
            width,
            theme,
            id=case,
            marks=pytest.mark.case_detail(f"{width}px・{theme}で旧版の影響と新版準備を確認する。"),
        )
        for case, width, theme in DEFAULT_CAPTURE_CASES
    ],
)
def test_chapter13_prepares_successor_without_overwrite(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """検証環境の必須入力の影響を読み、公開済み旧版に手を加えず新版登録を開く。"""
    api, page, _ = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    form = deepcopy(FORM)
    form["spec"]["info"]["version"] = "1.0.0"
    path, original = publish(api, owner, form)
    old = original["id"]
    legacy = f"/api/invoke/{FORM['slug']}/sandbox/finance/items"
    shared = (
        api.post(
            path + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "共同棚卸"},
        )
        .raise_for_status()
        .json()
    )
    api.post(
        "/api/requests/" + shared["id"],
        headers=owner,
        json={"action": "approve", "revision": shared["revision"], "reason": "範囲を確認"},
    ).raise_for_status()
    other_path, other = publish(api, owner, {**FORM, "name": "配送追跡", "slug": "unrelated-tracking"})
    pending = (
        api.post(
            path + "/requests",
            headers=user,
            json={
                "project": "finance",
                "environment": "sandbox",
                "personal": True,
                "reason": "個人の棚卸",
            },
        )
        .raise_for_status()
        .json()
    )
    assert pending["status"] == "pending"

    def snapshot():
        return (
            api.get(path, headers=owner).raise_for_status().json(),
            api.get(other_path, headers=owner).raise_for_status().json(),
            api.get("/api/requests", headers=user, params={"asset_id": old}).raise_for_status().json(),
        )

    before = snapshot()
    assert before[0]["published"] and before[1]["published"] and old != other["id"]
    assert before[0]["access_counts"]["sandbox"] == {"approved": 1, "pending": 1}
    token = invocation_headers(api, user)
    assert api.get(legacy, headers=token).status_code == 200
    changes: list[tuple[str, str]] = []

    def observe(out: Request) -> None:
        endpoint = urlsplit(out.url).path
        if endpoint.startswith("/api/apis") and out.method in {"POST", "PUT", "PATCH", "DELETE"}:
            changes.append((out.method, endpoint))

    page.on("request", observe)
    page.set_viewport_size({"width": width, "height": 900})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/api/" + old)
    page.get_by_role("button", name="内容を編集", exact=True).click()
    updated = deepcopy(form["spec"])
    updated["paths"]["/items"]["get"]["parameters"] = [
        {
            "in": "query",
            "name": "warehouse_code",
            "required": True,
            "schema": {"type": "string"},
            "example": "SYN-01",
        }
    ]
    page.locator("#spec").fill(json.dumps(updated))
    with page.expect_response(
        lambda response: (
            response.request.method == "POST" and urlsplit(response.url).path == path + "/change-preview"
        )
    ) as preview:
        page.get_by_role("button", name="変更の影響を確認", exact=True).press("Enter")
    assert preview.value.ok
    panel = page.locator("#listing-impact")
    expect(panel).to_contain_text("基本版（検証）　終了する利用権 1件・審査中の申請 1件")
    expect(panel).to_contain_text("必須入力追加：query.warehouse_code")
    expect(panel).to_contain_text("本番　終了する利用権 0件・審査中の申請 0件")
    if width == 390:
        expect(panel).to_be_visible()
        assert page.viewport_size and page.viewport_size["width"] == 390
    capture_scene(request.node, page, 447, 4, "provider", panel)
    capture_image(
        request.node,
        f"version-preview/{width}-{theme}",
        page,
        "version-impact-without-overwrite",
        "旧版の変更影響を保存せず確認",
    )
    assert snapshot() == before
    discarded: list[tuple[str, str]] = []

    def discard_unsaved(dialog: Dialog) -> None:
        discarded.append((dialog.type, dialog.message))
        dialog.accept()

    page.once("dialog", discard_unsaved)
    navigate(page, "提供するAPI")
    assert len(discarded) == 1 and discarded[0][0] == "confirm"
    assert "未保存の入力" in discarded[0][1]
    page.get_by_role("link", name="在庫", exact=True).click()
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/api/" + old)
    expect(page.get_by_role("heading", name="在庫", exact=True)).to_be_visible()
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    successor = page.get_by_role("link", name="同じ商品の新版を登録", exact=True)
    video_detail("start-successor", successor)
    successor.press("Enter")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/register?version_of=" + old)
    notice = page.get_by_text("新版は公開後に個別の利用申請が必要です。", exact=False)
    expect(notice).to_be_visible()
    video_detail("successor-form", notice)
    capture_image(
        request.node,
        f"version-preview/{width}-{theme}",
        page,
        "successor-prepared-without-overwrite",
        "同じ商品の新版登録を開き、旧版は保存しない",
    )
    assert changes == [("POST", path + "/change-preview")]
    assert snapshot() == before
    assert api.get(legacy, headers=token).status_code == 200
