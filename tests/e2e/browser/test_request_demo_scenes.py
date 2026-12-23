"""第5編の取下げと別申請の再提出を、本人の実画面の操作で確認する。"""

from typing import Any
from urllib.parse import urlsplit

import httpx
import pytest
from playwright.sync_api import Page, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]

ORIGINAL = "在庫の差分確認"
WITHDRAWING = "予定変更により申請を終了"
REVISED = "合成倉庫の棚卸差分を検証"
DECISION = "棚卸対象と用途を明記してください"
TERMS = "合成データだけを利用する基本版の規約"

VIEWS = (
    pytest.param(
        390, "light", id="mobile-light", marks=pytest.mark.case_detail("狭幅の明色で操作する。")
    ),
    pytest.param(390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅の暗色で操作する。")),
    pytest.param(
        1280, "light", id="standard-light", marks=pytest.mark.case_detail("中幅の明色で操作する。")
    ),
    pytest.param(
        1280, "dark", id="standard-dark", marks=pytest.mark.case_detail("中幅の暗色で操作する。")
    ),
    pytest.param(
        1440, "light", id="wide-light", marks=pytest.mark.case_detail("広幅の明色で操作する。")
    ),
    pytest.param(1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("広幅の暗色で操作する。")),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


def seed_requests(api: httpx.Client) -> tuple[str, dict[str, Any], dict[str, Any]]:
    """本人の共有申請と別の却下済み個人申請を、実APIで準備する。"""
    provider, user = (headers(api, role) for role in ("provider", "consumer"))
    path, _ = publish(
        api,
        provider,
        {**FORM, "offers": {"sandbox": {"route": "provider", "terms": TERMS}}},
    )
    offer = api.get(path, headers=user).raise_for_status().json()["offers"]["sandbox"]["version"]
    pending = (
        api.post(
            path + "/requests",
            headers=user,
            json={"project": "finance", "environment": "production", "reason": WITHDRAWING},
        )
        .raise_for_status()
        .json()
    )
    original = (
        api.post(
            path + "/requests",
            headers=user,
            json={
                "project": "finance",
                "personal": True,
                "environment": "sandbox",
                "reason": ORIGINAL,
                "terms_accepted": True,
                "offer_version": offer,
            },
        )
        .raise_for_status()
        .json()
    )
    rejected = (
        api.post(
            "/api/requests/" + original["id"],
            headers=provider,
            json={"action": "reject", "reason": DECISION, "revision": original["revision"]},
        )
        .raise_for_status()
        .json()
    )
    assert pending["id"] != rejected["id"] and rejected["status"] == "rejected"
    return path, pending, rejected


def watch_posts(page: Page, endpoint: str) -> list[object]:
    """指定の申請先へ送った内容だけを観測する。"""
    posts: list[object] = []
    page.on(
        "request",
        lambda req: (
            posts.append(req.post_data_json)
            if req.method == "POST" and urlsplit(req.url).path == endpoint
            else None
        ),
    )
    return posts


@pytest.mark.parametrize(("width", "mode"), VIEWS)
def test_request_demo_scenes(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, mode: str
) -> None:
    """本人の取下げと、別の却下済み申請の引継ぎ・再同意・再提出を同じ一覧で確かめる。"""
    api, page, capture = portal_session
    path, pending, rejected = seed_requests(api)
    page.set_viewport_size({"width": width, "height": 850})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "自分の申請")
    book = page.get_by_role("table", name="自分の申請", exact=True)
    mine = book.get_by_role("row").filter(has_text=WITHDRAWING)
    expect(mine).to_contain_text("finance · 本番")
    expect(mine).to_contain_text("承認待ち")
    reason = mine.get_by_label("取下げ理由")
    withdraw = mine.get_by_role("button", name="申請を取り下げる", exact=True)
    withdraw.scroll_into_view_if_needed()
    expect(withdraw).to_be_in_viewport()
    capture_scene(request.node, page, 439, 0, "consumer", withdraw)
    withdraw_path = "/api/requests/" + pending["id"]
    updates = watch_posts(page, withdraw_path)
    withdraw.press("Enter")
    dialog = page.get_by_role("dialog", name="申請を取り下げますか？")
    modal_reason = dialog.get_by_label("確定時に記録する理由")
    expect(modal_reason).to_be_focused()
    expect(modal_reason).to_have_value("")
    expect(dialog).to_contain_text("finance · 本番 · プロジェクト申請")
    expect(dialog).to_contain_text("この申請の審査を終了します")
    if width == 390:
        assert dialog.evaluate("(element) => element.getBoundingClientRect().width < innerWidth")
    capture_scene(request.node, page, 439, 4, "consumer", dialog)
    modal_reason.fill("利用計画を変更したため")
    modal_reason.press("Escape")
    expect(dialog).to_have_count(0)
    expect(withdraw).to_be_focused()
    expect(reason).to_have_value("利用計画を変更したため")
    assert not updates
    withdraw.press("Enter")
    expect(modal_reason).to_have_value("利用計画を変更したため")
    with page.expect_response(
        lambda response: (
            response.request.method == "POST" and urlsplit(response.url).path == withdraw_path
        )
    ) as withdrawn:
        dialog.get_by_role("button", name="取り下げる", exact=True).press("Enter")
    assert withdrawn.value.ok and withdrawn.value.json()["id"] == pending["id"]
    expect(mine.get_by_text("取下げ済み", exact=True)).to_be_visible()
    assert len(updates) == 1

    old = book.get_by_role("row").filter(has_text=ORIGINAL)
    expect(old.get_by_text("却下", exact=True)).to_be_visible()
    expect(old).to_contain_text(DECISION)
    retry = old.get_by_role("link", name="内容を修正して再申請", exact=True)
    retry.scroll_into_view_if_needed()
    expect(retry).to_be_in_viewport()
    capture_scene(request.node, page, 439, 8, "consumer", retry)
    retry.press("Enter")
    expect(page.locator("#project")).to_have_value("finance")
    expect(page.locator("#grant-kind")).to_have_value("personal")
    expect(page.locator("#environment")).to_have_value("sandbox")
    purpose = page.locator("#reason")
    expect(purpose).to_have_value(ORIGINAL)
    expect(page.get_by_text("前回の却下理由　" + DECISION, exact=True)).to_be_visible()
    purpose.focus()
    expect(purpose).to_be_in_viewport()
    capture_scene(request.node, page, 439, 12, "consumer", purpose)

    purpose.fill(REVISED)
    consent = page.get_by_label("基本版（検証）の利用規約に同意する")
    expect(page.get_by_text(TERMS, exact=True)).to_be_visible()
    expect(consent).not_to_be_checked()
    submit = page.get_by_role("button", name="申請する", exact=True)
    endpoint = path + "/requests"
    sent = watch_posts(page, endpoint)
    submit.press("Enter")
    expect(consent).to_have_attribute("aria-invalid", "true")
    assert not sent
    consent.press("Space")
    expect(consent).to_be_checked()
    capture_scene(request.node, page, 439, 16, "consumer", consent)
    with page.expect_response(
        lambda response: response.request.method == "POST" and urlsplit(response.url).path == endpoint
    ) as saved:
        submit.press("Enter")
    assert saved.value.status == 201 and len(sent) == 1
    result = saved.value.json()
    assert (result["id"], result["status"], result["revision"]) == (
        rejected["id"],
        "pending",
        rejected["revision"] + 1,
    )
    new = book.get_by_role("row").filter(has_text=REVISED)
    expect(new.get_by_text("承認待ち", exact=True)).to_be_visible()
    expect(mine.get_by_text("取下げ済み", exact=True)).to_be_visible()
    progress = new.locator("xpath=following-sibling::tr[1]").locator("summary")
    progress.press("Space")
    expect(progress.locator("..")).to_have_js_property("open", True)
    status = new.get_by_text("承認待ち", exact=True)
    status.scroll_into_view_if_needed()
    capture_scene(request.node, page, 439, 19, "consumer", status)
    capture(page, "request-demo-resubmitted", "別の申請は再提出後に承認待ち、先の申請は取下げ済み")
