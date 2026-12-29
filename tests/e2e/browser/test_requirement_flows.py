"""利用者が承認待ちの申請を取り下げると画面に反映され、同じ環境に再申請できる。"""

import json
import os
import re
from collections.abc import Callable, Iterator
from copy import deepcopy
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from playwright.sync_api import Locator, Page, Request, Route, expect, sync_playwright

from tests.e2e.browser.test_layout import assert_action_spacing
from tests.e2e.deployed.test_portal import verify_board_snapshot
from tests.support.accessibility import axe_script as axe_script
from tests.support.accessibility import check_controls
from tests.support.browser_time import expect_tokyo_time
from tests.support.catalog import FORM, approved, headers, invocation_headers, publish_asset
from tests.support.catalog_journey import (
    approve_in_browser,
    browser_evidence,
    confirm_credential_options,
    navigate,
    open_product_page,
)
from tests.support.guide_pages import guide_page
from tests.support.list_layout import assert_table_fits_page, visible_table_ratio
from tests.support.portal_server import serve_portal
from tests.support.screenshots import capture_scene

PortalSession = tuple[httpx.Client, Page, Callable[[Page | Locator, str, str], None]]


@pytest.fixture
def portal_session(tmp_path: Path, request: pytest.FixtureRequest) -> Iterator[PortalSession]:
    env = {**os.environ, "TSUGITE_DEMO": "1", "DATABASE_URL": f"sqlite:///{tmp_path / 'portal.db'}"}
    with (
        serve_portal(env) as url,
        httpx.Client(base_url=url, trust_env=False) as api,
        sync_playwright() as pw,
    ):
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH") or None)
        page = browser.new_page(timezone_id="Asia/Tokyo")
        with browser_evidence(request.node, request.node.name, page, page) as capture:
            yield api, page, capture
        browser.close()


def open_portal(api: httpx.Client, page: Page, role: str) -> None:
    page.goto(str(api.base_url))
    page.get_by_role("button", name=role, exact=True).click()
    expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_be_visible()


def publish(
    api: httpx.Client, owner: dict[str, str], form: dict[str, Any]
) -> tuple[str, dict[str, Any]]:
    product = api.post("/api/apis", headers=owner, json=form).raise_for_status().json()
    url = "/api/apis/" + product["id"]
    return url, publish_asset(api, url, owner).raise_for_status().json()


def test_withdraw_pending(portal_session: PortalSession) -> None:
    """利用者が承認待ちの申請を取り下げると画面に反映され、同じ環境に再申請できる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    url, _ = publish(api, owner, FORM)
    data = {"environment": "sandbox", "project": "finance", "reason": "利用検討"}
    assert (
        api.post(url + "/requests", headers=user, json=data).raise_for_status().json()["status"]
        == "pending"
    )
    open_portal(api, page, "利用チーム")
    navigate(page, "自分の申請")
    reason = page.get_by_label("取下げ理由")
    withdraw = page.get_by_role("button", name="申請を取り下げる")
    guide_page(reason, "status-4")
    withdraw.press("Enter")
    dialog = page.get_by_role("dialog", name="申請を取り下げますか？")
    modal_reason = dialog.get_by_label("確定時に記録する理由")
    confirm = dialog.get_by_role("button", name="取り下げる", exact=True)
    expect(modal_reason).to_be_focused()
    confirm.press("Enter")
    expect(modal_reason).to_be_focused()
    assert modal_reason.evaluate("(field) => field.validity.valueMissing")
    expect(dialog).to_be_visible()
    modal_reason.fill("利用計画変更")
    dialog.get_by_role("button", name="キャンセル", exact=True).click()
    expect(dialog).to_have_count(0)
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(reason).to_have_value("利用計画変更")
    expect(page.get_by_role("group", name="申請・利用権の変更").first).to_be_visible()
    expect(page.get_by_role("row").filter(has=reason)).to_contain_text("承認待ち")
    withdraw.press("Enter")
    modal_reason.fill("計画を変更したため申請を終了")
    confirm.press("Enter")
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(
        page.get_by_role("row").filter(has_text="finance · 検証").get_by_text("取下げ済み", exact=True)
    ).to_be_visible()
    capture(page, "withdrawn", "利用者が取り下げた検証環境の申請")
    assert (
        api.post(url + "/requests", headers=user, json=data).raise_for_status().json()["status"]
        == "pending"
    )


def test_editor_keeps_input_on_error_and_session_expiry(
    portal_session: PortalSession, axe_script: Path
) -> None:
    """提供者が入力を保持したまま形式を修正し、同じ利用者で再ログインして編集を再開できる。"""
    api, page, capture = portal_session
    open_portal(api, page, "提供チーム")
    page.goto(str(api.base_url).rstrip("/") + "/#/register")
    name = page.locator("#name")
    slug = page.locator("#api-slug")
    name.fill("在庫照会の編集")
    slug.fill("Bad Slug")
    page.get_by_role("button", name="接続先と仕様", exact=True).press("Enter")
    save = page.get_by_role("button", name="下書きを保存")
    creations = []
    page.on(
        "request",
        lambda item: (
            creations.append(item.url)
            if item.method == "POST" and urlsplit(item.url).path == "/api/apis"
            else None
        ),
    )
    save.press("Enter")
    expect(page.locator("#listing-errors")).to_be_focused()
    expect(page.locator("#listing-errors a")).to_have_count(2)
    page.locator('#listing-errors a[href="#api-slug"]').press("Enter")
    expect(slug).to_be_focused()
    expect(slug).to_have_attribute("aria-invalid", "true")
    expect(name).to_have_value("在庫照会の編集")
    check_controls(page, axe_script)
    capture(page, "invalid-slug", "識別名に修正理由が表示され、他の入力が維持されている")
    viewport = page.viewport_size
    assert viewport is not None
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator('#listing-errors a[href="#sandbox"]').press("Enter")
    expect(page.locator("#sandbox")).to_be_focused()
    expect(page.locator("#sandbox-error")).to_be_visible()
    try:
        assert_action_spacing(page)
    except AssertionError as failure:
        raise AssertionError(f"[registration-error-spacing] {failure}") from failure
    page.get_by_role("button", name="基本情報", exact=True).press("Enter")
    expect(page.locator("#api-slug-error")).to_be_visible()
    page.get_by_role("button", name="商品説明", exact=True).press("Enter")
    expect(name).to_have_value("在庫照会の編集")
    page.evaluate("document.fonts.ready")
    preview = page.get_by_text("説明のプレビュー", exact=True)
    description = page.locator("#summary")
    narrow_note, narrow_preview = description.bounding_box(), preview.bounding_box()
    assert (
        narrow_note
        and narrow_preview
        and narrow_preview["y"] >= narrow_note["y"] + narrow_note["height"]
    )
    assert_action_spacing(page)
    capture(page, "register-errors-390", "狭幅で識別名と接続先のエラーを示した商品登録")
    page.set_viewport_size(viewport)
    wide_note, wide_preview = description.bounding_box(), preview.bounding_box()
    assert wide_note and wide_preview and wide_preview["x"] >= wide_note["x"] + wide_note["width"]
    assert_action_spacing(page)
    assert creations == []
    description.fill("架空の倉庫で在庫を照会する")
    page.get_by_role("button", name="基本情報", exact=True).press("Enter")
    slug.fill("stock-edit")
    page.locator('#listing-errors a[href="#sandbox"]').press("Enter")
    expect(page.locator("#sandbox")).to_be_focused()
    page.locator("#sandbox").select_option(label="公開HTTPS URLを入力")
    destination = page.locator("#url-sandbox")
    page.set_viewport_size({"width": 390, "height": 844})
    expect(destination).to_be_visible()
    expect(destination).to_have_js_property("required", True)
    expect(description).to_have_value("架空の倉庫で在庫を照会する")
    bad_url = "http://inventory.example.test/v1"
    destination.fill(bad_url)
    save.press("Enter")
    expect(page.locator("#listing-errors")).to_be_focused()
    error_link = page.locator('#listing-errors a[href="#url-sandbox"]')
    error_link.press("Enter")
    expect(destination).to_be_focused()
    expect(destination).to_have_attribute("aria-invalid", "true")
    error = page.locator("#url-sandbox-error")
    expect(error, "[registration-public-url-inline]").to_have_text(
        "https:// で始まる公開ベースURLを入力してください"
    )
    assert (error.get_attribute("id") or "") in (
        destination.get_attribute("aria-describedby") or ""
    ).split()
    bounds, reason = destination.bounding_box(), error.bounding_box()
    assert bounds and reason and reason["y"] >= bounds["y"] + bounds["height"]
    expect(destination).to_have_value(bad_url)
    expect(name).to_have_value("在庫照会の編集")
    expect(slug).to_have_value("stock-edit")
    expect(description).to_have_value("架空の倉庫で在庫を照会する")
    assert creations == []
    assert_action_spacing(page)
    capture(page, "register-public-url-error-390", "狭幅で公開URLの下にエラーを示し、他の入力を保つ")
    page.set_viewport_size(viewport)
    destination.fill("https://inventory.example.org/v1")
    page.route(
        "**/api/apis", lambda route: route.fulfill(status=401, json={"detail": "ログインしてください"})
    )
    save.click()
    page.get_by_role("button", name="提供チーム", exact=True).click()
    expect(name).to_have_value("在庫照会の編集")
    expect(slug).to_have_value("stock-edit")
    expect(destination).to_be_visible()
    expect(destination).to_have_value("https://inventory.example.org/v1")
    capture(page, "resumed-editor", "同じ提供者で再ログインした後の編集内容")


def test_release_history(portal_session: PortalSession) -> None:
    """利用者が商品画面で旧版と新版の版番号、追加された操作と提供者の説明を確認できる。"""
    api, page, capture = portal_session
    owner = headers(api, "provider")
    original = deepcopy(FORM)
    original["spec"]["paths"]["/items"]["get"]["responses"]["204"] = {"description": "在庫なし"}
    url, first = publish(api, owner, original)
    update = deepcopy(FORM)
    update["spec"]["info"]["version"] = "2.0"
    update["spec"]["paths"]["/health"] = deepcopy(update["spec"]["paths"]["/items"])
    browser = page.context.browser
    assert browser is not None
    editor = browser.new_page()
    open_portal(api, editor, "提供チーム")
    navigate(editor, "提供するAPI")
    editor.get_by_role("link", name="在庫", exact=True).click()
    guide_page(editor.get_by_role("button", name="内容を編集"), "edit-1")
    editor.get_by_role("button", name="内容を編集").click()
    editor.locator("#spec").fill(json.dumps(update["spec"]))
    check_changes = editor.get_by_role("button", name="変更の影響を確認", exact=True)
    guide_page(check_changes, "edit-2")
    with editor.expect_response(lambda response: "/change-preview?" in response.url) as preview:
        check_changes.click()
    warnings = preview.value.json()["warnings"]
    assert warnings == ["GET /items の成功応答削除：204"]
    expect(editor.locator("#listing-impact")).to_contain_text("既存呼び出しへの注意：" + warnings[0])
    expect(editor.locator("#listing-impact")).to_contain_text("追加：GET /health")
    expect(editor.locator("#listing-impact")).to_contain_text("本番　終了する利用権 0件")
    assert api.get(url, headers=owner).json()["revision"] == first["revision"]
    capture(editor, "change-impact", "保存前の環境別影響件数とOpenAPI差分")
    editor.locator("#release-note").fill("稼働状況を追加")
    expect(editor.locator("#listing-impact")).to_be_empty()
    editor.get_by_role("button", name="変更の影響を確認").click()
    expect(editor.locator("#listing-impact")).to_contain_text("追加：GET /health")
    editor.get_by_role("button", name="変更を保存").click()
    expect(
        editor.get_by_text("下書きを保存しました。仕様を確認して公開してください。", exact=True)
    ).to_be_visible()
    guide_page(editor.get_by_role("button", name="公開申請する"), "edit-3", "publish-6")
    editor.get_by_role("button", name="公開申請する").click()
    approve_in_browser(browser, editor, str(api.base_url).rstrip("/"), "在庫")
    expect(editor.get_by_role("heading", level=1, name="在庫", exact=True)).to_be_visible(timeout=30000)
    expect(editor.get_by_role("button", name="掲載を取り下げる")).to_be_visible()
    editor.get_by_role("button", name="内容を編集").click()
    editor.locator("#summary").fill("棚卸しで使う在庫の説明")
    editor.get_by_role("button", name="変更を保存").click()
    expect(editor.get_by_text("掲載内容を保存しました", exact=True)).to_be_visible()
    expect(editor.get_by_role("button", name="掲載を取り下げる")).to_be_visible()
    editor.close()
    open_portal(api, page, "利用チーム")
    navigate(page, "APIカタログ")
    page.get_by_role("link", name="在庫", exact=True).click()
    table = page.get_by_role("table", name="公開版の変更履歴")
    expect(table).to_have_count(0)
    open_product_page(page, "変更履歴")
    expect(table.get_by_role("columnheader")).to_have_text(
        ["公開版", "公開日", "APIバージョン", "OpenAPI", "変更内容", "提供者の説明"]
    )
    first = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name="第1版"))
    second = table.get_by_role("row").filter(has=page.get_by_role("rowheader", name="第2版"))
    expect(first.get_by_role("cell", name="1.0", exact=True)).to_be_visible()
    expect(second.get_by_role("cell", name="2.0", exact=True)).to_be_visible()
    expect(second.get_by_role("listitem").filter(has_text="GET /health")).to_be_visible()
    expect(second.get_by_role("cell", name="稼働状況を追加")).to_be_visible()
    capture(page, "versions", "公開版ごとの仕様と追加された操作")


def test_ordered_review(portal_session: PortalSession) -> None:
    """部署リーダーの判断が済むまで提供者は承認できず、最終承認後に呼び出しが成功する。"""
    api, page, capture = portal_session
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    api.put(
        "/api/workspace/units/review", headers=admin, json={"name": "審査部", "kind": "department"}
    ).raise_for_status()
    lead = (
        api.post(
            "/api/members",
            headers=admin,
            json={
                "full_name": "試験 花子",
                "email": "lead@example.org",
                "role": "consumer",
                "project": "finance",
            },
        )
        .raise_for_status()
        .json()
    )
    for subject, leader in (("consumer", False), (lead["subject"], True)):
        api.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": "review", "leader": leader},
        ).raise_for_status()
    url, asset = publish(
        api,
        owner,
        {**FORM, "offers": {"sandbox": {"route": "custom", "steps": ["unit/review", "provider"]}}},
    )
    row = (
        api.post(
            url + "/requests",
            headers=user,
            json={"environment": "sandbox", "project": "finance", "reason": "棚卸"},
        )
        .raise_for_status()
        .json()
    )
    endpoint = "/api/requests/" + row["id"]

    def decide(actor: dict[str, str], revision: int) -> httpx.Response:
        return api.post(
            endpoint,
            headers=actor,
            json={"action": "approve", "reason": "確認済み", "revision": revision},
        )

    assert decide(owner, row["revision"]).status_code == 403
    call = invocation_headers(api, user)
    path = f"/api/invoke/{asset['id']}/sandbox/finance/items"
    assert api.get(path, headers=call).status_code == 403
    row = decide(headers(api, "lead@example.org"), row["revision"]).raise_for_status().json()
    assert row["stage"] == "provider" and row["status"] == "pending"
    assert api.get(path, headers=call).status_code == 403
    open_portal(api, page, "提供チーム")
    navigate(page, "届いた申請")
    guide_page(page.get_by_text("利用目的　棚卸", exact=True), "review-1")
    page.get_by_label("承認・却下理由").fill("本番前確認")
    guide_page(page.get_by_role("button", name="承認", exact=True), "review-2")
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="承認", exact=True).click()
    expect(page.get_by_text("申請状態を更新しました")).to_be_visible()
    assert api.get(path, headers=call).status_code == 200
    capture(page, "approved", "部署リーダーに続いて提供者が最終承認した申請")
    reason = page.get_by_label("取消理由")
    revoke = page.get_by_role("button", name="権限を取り消す")
    guide_page(revoke, "review-3")
    revoke.click()
    expect(reason).to_have_attribute("aria-invalid", "true")
    reason.fill("利用を終了")
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as cancelled:
        revoke.click()
    assert "利用権を取り消しますか" in cancelled.value.message
    expect(reason).to_have_value("利用を終了")
    assert api.get(path, headers=call).status_code == 200
    page.once(
        "dialog",
        lambda dialog: (
            dialog.accept(dialog.default_value) if dialog.type == "prompt" else dialog.accept()
        ),
    )
    page.get_by_role("button", name="権限を取り消す").click()
    expect(page.get_by_text("判断理由　利用を終了")).to_be_visible()
    assert api.get(path, headers=call).status_code == 403


def test_admin_stops_target_after_denial(portal_session: PortalSession) -> None:
    """拒否を記録した対象APIを管理者が一時停止し、許可済みの呼び出しだけを対象別に止められる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    asset, url, path = approved(api, owner, user)
    assert api.put(url + "/suspension?suspended=true", headers=owner).status_code == 403
    call = invocation_headers(api, user)
    _, _, other_path = approved(api, owner, user, slug="other-stock-lookup")
    assert api.get(path, headers=call).status_code == 200
    assert api.get(other_path, headers=call).status_code == 200
    denied = api.get(path.replace("/sandbox/", "/production/"), headers=call)
    assert denied.status_code == 403
    logs = (
        api.get(
            "/api/access-logs",
            headers=headers(api, "admin"),
            params={"scope": "audit", "asset_id": asset},
        )
        .raise_for_status()
        .json()
    )
    assert any(
        row["request_id"] == denied.headers["x-request-id"] and row["status"] == 403 for row in logs
    )
    open_portal(api, page, "管理者")
    navigate(page, "アクセスログ")
    expect(page.get_by_text("条件に一致するアクセスログはありません。")).to_be_visible()
    navigate(page, "監査履歴")
    page.get_by_role("row").filter(has_text=denied.headers["x-request-id"]).click()
    page.get_by_role("link", name="対象APIを開く").click()
    open_product_page(page, "アクセス制御")
    stop = page.get_by_role("button", name=re.compile(r"API.*一時停止|全アクセス.*停止"))
    expect(stop).to_be_visible()
    stop.click()
    confirmation = page.get_by_role("dialog", name="APIへのアクセスを一時停止しますか？")
    confirmation.get_by_label("停止理由").fill("合成の対象API保守")
    confirmation.get_by_role("button", name="停止する", exact=True).click()
    page.once("dialog", lambda dialog: dialog.accept())
    expect(page.get_by_role("button", name=re.compile("再開"))).to_be_visible()
    assert api.get(path, headers=call).status_code == 403
    assert api.get(other_path, headers=call).status_code == 200
    capture(page, "suspended", "拒否を検知した対象APIの一時停止")
    page.get_by_role("button", name="APIへのアクセスを再開").click()
    expect(stop).to_be_visible()
    assert api.get(path, headers=call).status_code == 200


def test_access_log_detail_and_support(portal_session: PortalSession) -> None:
    """利用者が2ページ目の1件を開き、同じリクエストIDで質問と問い合わせを送れる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    _, _, path = approved(api, owner, user)
    call = invocation_headers(api, user)
    ids = [api.get(path, headers=call).raise_for_status().headers["x-request-id"] for _ in range(21)]
    open_portal(api, page, "利用チーム")
    navigate(page, "アクセスログ")
    listing = page.get_by_role("table", name="アクセスログ一覧")
    expect(listing.get_by_role("link")).to_have_count(20)
    # 横幅があっても表示領域の高さが限られるウィンドウでも、検索条件と表の余白を確かめる。
    for width, height in ((1366, 768), (1366, 572), (390, 844), (320, 640)):
        page.set_viewport_size({"width": width, "height": height})
        # matchMedia の change がナビゲーションに反映されてから表を計測する。
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "false" if width <= 780 else "true"
        )
        expect(page.get_by_label("照合するリクエストID")).to_be_visible()
        expect(page.get_by_label("期間", exact=True)).to_be_visible()
        ratio = visible_table_ratio(listing)
        minimum = 0.52 if width == 320 else 0.62 if width == 390 else 0.65 if height == 572 else 0.70
        assert ratio >= minimum, f"[log-table-visible-area] {width}×{height}: {ratio:.6f} < {minimum}"
        if width == 390:
            assert_log_columns(listing, ids[1:], capture)
        download = page.get_by_role("button", name="アクセスログをダウンロードして保存")
        more = page.get_by_role("button", name="詳細条件", exact=True)
        position = download.bounding_box()
        more.press("Enter")
        dialog = page.get_by_role("dialog", name="詳細条件")
        expect(dialog.get_by_label("HTTPステータス")).to_be_visible()
        assert position is not None and download.bounding_box() == position
        page.keyboard.press("Escape")
        expect(dialog).to_be_hidden()
        expect(more).to_be_focused()
        assert download.bounding_box() == position
    capture(page, "log-list", "IDと期間を一覧と一緒に確認できるスマートフォンのアクセスログ")
    page.get_by_role("button", name="次へ", exact=True).click()
    expect(listing.get_by_role("link")).to_have_count(1)
    request_link = listing.get_by_role("link", name=ids[0], exact=True)
    guide_page(request_link, "logs-3")
    request_link.press("Enter")
    detail = page.get_by_role("table", name="呼び出しの詳細")
    expect(detail).to_contain_text(ids[0])
    expect(detail).not_to_contain_text(ids[1])
    expect(detail).to_contain_text("成功（HTTP 200）")
    page.reload()
    expect(detail).to_contain_text("呼び出し開始", timeout=30_000)
    for width in (1366, 390, 320):
        page.set_viewport_size({"width": width, "height": 640})
        assert_table_fits_page(detail)
    capture(page.locator("html"), "log-detail", "アクセスログ詳細の全項目と操作")
    page.get_by_role("button", name="このIDでチャットに質問").click()
    page.get_by_label("質問", exact=True).fill("処理に何ミリ秒かかった？")
    page.get_by_role("button", name="質問を送信", exact=True).click()
    expect(page.get_by_role("log")).to_contain_text(" ms")
    page.get_by_role("link", name="アクセスログの詳細へ戻る").click()
    page.get_by_role("button", name="このIDで問い合わせる").click()
    page.get_by_label("問い合わせ内容").fill("この呼び出しを確認してください")
    page.get_by_role("button", name="問い合わせを送信").click()
    expect(page.get_by_role("status")).to_contain_text("受付番号")
    page.get_by_role("link", name="自分の問い合わせ").click()
    expect(page.get_by_role("row").filter(has_text=ids[0])).to_contain_text(
        "この呼び出しを確認してください"
    )


def test_access_log_calendar_period(portal_session: PortalSession) -> None:
    """月をまたぐ日付の選択・時刻の直接入力・不正な期間の修正・相対期間への復帰を確認する。"""
    api, page, capture = portal_session
    open_portal(api, page, "利用チーム")
    navigate(page, "アクセスログ")
    period = page.get_by_label("期間", exact=True)
    guide_page(period, "logs-1")
    guide_page(page.get_by_label("照合するリクエストID"), "logs-2")
    period.select_option("custom")
    page.set_viewport_size({"width": 320, "height": 640})
    bounds = page.locator(".absolute-period").bounding_box()
    assert bounds and 0 <= bounds["x"] and bounds["x"] + bounds["width"] <= 320
    page.set_viewport_size({"width": 1280, "height": 800})
    start = page.get_by_label("開始日", exact=True)
    end = page.get_by_label("終了日", exact=True)
    start.fill("2026-10-01")
    end.fill("2026-10-01")
    page.get_by_role("button", name="開始 2026-10-31").click()
    expect(start).to_have_value("2026-10-31")
    page.get_by_role("button", name="終了の翌月").click()
    page.get_by_role("button", name="終了 2026-11-01").click()
    page.get_by_role("button", name="終了の前月").click()
    expect(end).to_have_value("2026-11-01")
    page.get_by_role("button", name="終了の翌月").click()
    page.get_by_label("開始時刻（UTC）").fill("23:45")
    page.get_by_label("終了時刻（UTC）").fill("00:15")
    capture(page.locator(".absolute-period"), "log-period", "月末から翌月にかけてUTC日時を指定")
    end.fill("2026-10-30")
    apply = page.get_by_role("button", name="条件を適用")
    apply.click()
    expect(start).to_have_value("2026-10-31")
    expect(end).to_be_visible()
    end.fill("2026-11-01")
    with page.expect_request(lambda req: "/api/access-logs?" in req.url) as search:
        apply.click()
    query = parse_qs(urlsplit(search.value.url).query)
    assert query["start"] == ["2026-10-31T23:45:00Z"] and query["end"] == ["2026-11-01T00:15:00Z"]
    expect(period).to_have_value("custom")
    expect(start).to_have_value("2026-10-31")
    expect(end).to_have_value("2026-11-01")
    calendars = page.get_by_role("button", name="カレンダーを表示", exact=True)
    expect(calendars).to_have_attribute("aria-expanded", "false")
    expect(page.locator(".calendar-days").first).to_be_hidden()
    page.set_viewport_size({"width": 320, "height": 640})
    for label in ("開始日", "終了日", "開始時刻（UTC）", "終了時刻（UTC）"):
        entry = page.get_by_label(label, exact=True)
        expect(entry).to_be_visible()
        assert entry.evaluate(
            "el => el.scrollWidth <= el.clientWidth && el.getBoundingClientRect().right <= innerWidth"
        )
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    capture(
        page,
        "log-period-applied",
        "検索後も開始・終了日時を直接編集でき、月間カレンダーを省いて結果を表示",
    )
    calendars.press("Enter")
    expect(page.get_by_role("button", name="開始 2026-10-31")).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="終了の翌月").click()
    expect(page.get_by_role("button", name="終了 2026-12-01")).to_be_visible()
    page.get_by_role("button", name="カレンダーを隠す").click()
    expect(end).to_have_value("2026-11-01")
    period.select_option("1")
    expect(start).to_be_hidden()
    apply.click()
    expect(period).to_have_value("1")


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390px・明色で部署の監査履歴を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("390px・暗色で部署の監査履歴を確認する。"),
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("1280px・明色で部署の監査履歴を確認する。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("1280px・暗色で部署の監査履歴を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440px・明色で部署の監査履歴を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("1440px・暗色で部署の監査履歴を確認する。"),
        ),
    ),
)
def test_lead_access_audit(
    portal_session: PortalSession, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """部署リーダーが配下の呼び出しだけを一覧・詳細・出力で確認し、担当解除後は再表示できない。"""
    api, page, capture = portal_session
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    for unit, kind, parent in (
        ("sales", "department", ""),
        ("finance", "project", "sales"),
        ("receiving", "project", ""),
    ):
        api.put(
            "/api/workspace/units/" + unit,
            headers=admin,
            json={"kind": kind, "parent": parent, "name": unit},
        ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "provider", "unit_id": "sales", "leader": True},
    ).raise_for_status()
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": "consumer", "unit_id": "receiving", "leader": False},
    ).raise_for_status()
    asset, asset_url, path = approved(api, owner, user)
    separate = (
        api.post(
            asset_url + "/requests",
            headers=user,
            json={"project": "receiving", "environment": "sandbox", "reason": "入荷の業務を確認"},
        )
        .raise_for_status()
        .json()
    )
    api.post(
        "/api/requests/" + separate["id"],
        headers=owner,
        json={"action": "approve", "revision": separate["revision"], "reason": "用途を確認"},
    ).raise_for_status()
    separate_trace = (
        api.get(
            path.replace("/finance/", "/receiving/"),
            headers=invocation_headers(api, user, project="receiving"),
        )
        .raise_for_status()
        .headers["x-request-id"]
    )
    trace = (
        api.get(path, headers=invocation_headers(api, user)).raise_for_status().headers["x-request-id"]
    )
    scope = api.get("/api/me", headers=owner).raise_for_status().json()
    assert scope["leads"] == ["sales"] and not scope["admin"] and not scope["auditor"]
    page.set_viewport_size({"width": width, "height": 940})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "アクセスログ")
    expect(page.get_by_text("条件に一致するアクセスログはありません。")).to_be_visible()
    expect(page.get_by_role("link", name=trace, exact=True)).to_have_count(0)
    capture(
        page, "personal-log-empty-for-leader", "部署リーダーの本人画面にメンバーの呼び出しは表示されない"
    )
    navigate(page, "監査履歴")
    page.get_by_role("button", name="詳細条件", exact=True).click()
    page.get_by_label("集計する部署・プロジェクト").select_option("sales")
    page.get_by_role("button", name="条件を適用").click()
    table = page.get_by_role("table", name="監査履歴一覧")
    expect(table.get_by_role("row").filter(has_text=trace)).to_contain_text("consumer")
    expect(table.get_by_role("link", name=separate_trace, exact=True)).to_have_count(0)
    download = page.get_by_role("button", name="アクセスログをダウンロードして保存", exact=True)
    expect(download, "[department-audit-download-button]").to_be_visible()
    with (
        page.expect_request(
            lambda outgoing: (
                outgoing.method == "GET" and urlsplit(outgoing.url).path == "/api/access-logs/download"
            )
        ) as export_request,
        page.expect_download() as exported,
    ):
        download.click()
    export_url = urlsplit(export_request.value.url)
    export_query = parse_qs(export_url.query)
    assert export_query["scope"] == ["audit"] and export_query["unit"] == ["sales"]
    lines = exported.value.path().read_text(encoding="utf-8").splitlines()
    records = [json.loads(line) for line in lines]
    assert [(row["request_id"], row["actor"], row["project"], row["status"]) for row in records] == [
        (trace, "consumer", "finance", 200)
    ], "[department-audit-download-scope]"
    request.node.user_properties.append(
        (
            "finding",
            "同じ利用者の成功2件のうち、配下のfinance 1件だけを監査一覧とJSONLに表示し、"
            "配下でないreceivingの記録は含めない。部署リーダー本人のアクセスログには両方とも表示しない。",
        )
    )
    capture(page, "department-audit", "部署リーダーが配下のプロジェクトの呼び出しを監査")
    table.get_by_role("link", name=trace).click()
    expect(page.get_by_role("table", name="呼び出しの詳細")).to_contain_text(trace)
    expect(page.get_by_role("region", name="選択できる監査履歴")).to_have_count(0)
    # 第15編21秒は人間の呼び出しでなく、配下の定期バッチの実行結果を確認する場面。
    api.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"unit_id": "finance", "subject": "consumer", "leader": True},
    ).raise_for_status()
    key = (
        api.post(
            "/api/credentials",
            headers=user,
            json={
                "project": "finance",
                "name": "定期在庫バッチ",
                "kind": "shared",
                "mode": "system",
                "api_ids": [asset],
                "ttl_minutes": 2,
            },
        )
        .raise_for_status()
        .json()
    )
    client_id = key["client_id"]
    token = (
        api.post(
            "/api/auth/token",
            json={"client_id": client_id, "client_secret": key["client_secret"]},
        )
        .raise_for_status()
        .json()["access_token"]
    )
    batch = api.get(path, headers={"Authorization": "Bearer " + token}).raise_for_status()
    assert batch.status_code == 200
    batch_trace = batch.headers["x-request-id"]

    navigate(page, "監査履歴")
    period = page.get_by_label("期間", exact=True)
    period.select_option("24")
    page.get_by_role("button", name="詳細条件", exact=True).click()
    page.get_by_label("集計する部署・プロジェクト").select_option("sales")
    with page.expect_response(
        lambda response: (
            urlsplit(response.url).path == "/api/access-logs"
            and parse_qs(urlsplit(response.url).query).get("unit") == ["sales"]
        )
    ) as applied:
        page.get_by_role("button", name="条件を適用").click()
    assert applied.value.ok
    expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
    expect(period).to_be_visible()
    expect(period).to_have_value("24")
    expect(page.locator(".active-filters")).to_be_visible()
    batch_link = page.get_by_role("link", name=batch_trace, exact=True)
    batch_row = table.get_by_role("row").filter(has=batch_link)
    result = batch_row.get_by_role("cell", name="200 成功", exact=True)
    expect(result).to_be_visible()
    for label in ("system-" + client_id, "finance", "在庫", "GET /items"):
        expect(batch_row.get_by_role("cell", name=label, exact=True)).to_be_visible()
    expect(table.get_by_role("link", name=separate_trace, exact=True)).to_have_count(0)
    capture_scene(request.node, page, 449, 21, "leader", result)
    table.get_by_role("link", name=trace, exact=True).click()
    expect(page.get_by_role("table", name="呼び出しの詳細")).to_contain_text(trace)
    api.delete(
        "/api/workspace/memberships", headers=admin, params={"subject": "provider", "unit_id": "sales"}
    ).raise_for_status()
    page.reload()
    expect(page.get_by_role("alert")).to_be_visible(timeout=30_000)
    expect(page.get_by_role("table", name="呼び出しの詳細")).to_have_count(0)
    expect(page.get_by_role("link", name="監査履歴", exact=True)).to_have_count(0)
    current = api.get("/api/me", headers=owner).raise_for_status().json()
    assert current["leads"] == [] and not current["admin"] and not current["auditor"]
    blocked_detail = api.get(
        "/api/access-logs/detail",
        headers=owner,
        params={"scope": "audit", "unit": "sales", "request_id": trace},
    )
    blocked_download = api.get(export_url.path + "?" + export_url.query, headers=owner)
    for response in (blocked_detail, blocked_download):
        assert response.status_code == 403, "[department-audit-revoked]"
        assert "content-disposition" not in response.headers
        assert response.headers["content-type"].startswith("application/json")
        assert trace not in response.text and batch_trace not in response.text
    request.node.user_properties.append(
        ("finding", "担当解除後は同じ絞り込みのJSONLと同じ呼び出しの詳細を403で拒否し、記録を返さない。")
    )
    capture(
        page, "audit-detail-unavailable-after-handover", "担当を外れた後は同じ呼び出し履歴を開けない"
    )


def test_auditor_cross_checks_exports(portal_session: PortalSession) -> None:
    """監査担当が他の利用者のアクセスと業務監査を同じIDで照合し、両方の記録を保存できる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    _, _, path = approved(api, owner, user)
    call = invocation_headers(api, user)
    trace = api.get(path, headers=call).raise_for_status().headers["x-request-id"]
    open_portal(api, page, "監査担当")
    navigate(page, "監査履歴")
    page.get_by_label("照合するリクエストID").fill(trace)
    page.get_by_role("button", name="IDで検索").click()
    row = page.get_by_role("row").filter(has_text=trace)
    expect(row).to_contain_text("200")
    with page.expect_download() as access_file:
        page.get_by_role("button", name="アクセスログをダウンロード").click()
    access = [
        json.loads(line) for line in access_file.value.path().read_text(encoding="utf-8").splitlines()
    ]
    assert [(r["request_id"], r["actor"], r["status"]) for r in access] == [(trace, "consumer", 200)]
    capture(page, "access-export", "監査担当が保存したアクセス記録")
    row.get_by_role("link", name=trace).click()
    detail = page.get_by_role("table", name="呼び出しの詳細")
    for value in (trace, "consumer", "HTTP 200"):
        expect(detail).to_contain_text(value)
    assert_table_fits_page(detail)
    capture(page.locator("html"), "trace-access-detail", f"監査履歴詳細　{trace}・consumer・HTTP 200")
    page.get_by_role("button", name="このIDで問い合わせる").click()
    page.get_by_role("link", name="監査履歴の詳細へ戻る").click()
    expect(detail).to_contain_text(trace)
    page.get_by_role("button", name="業務操作履歴で照合").click()
    expect(page.get_by_label("リクエストID", exact=True)).to_have_value(trace)
    guide_page(page.get_by_role("button", name="業務監査をダウンロード"), "audit-3")
    with page.expect_download() as audit_file:
        page.get_by_role("button", name="業務監査をダウンロード").click()
    audit = [
        json.loads(line) for line in audit_file.value.path().read_text(encoding="utf-8").splitlines()
    ]
    assert {r["request_id"] for r in audit} == {trace}
    assert {r["action"] for r in audit} == {"invoke.start", "invoke.end"}
    history = page.get_by_role("table", name="業務操作履歴一覧")
    for action in ("invoke.start", "invoke.end"):
        entry = history.get_by_role("row").filter(has_text=action)
        expect(entry).to_contain_text(trace)
        expect_tokyo_time(entry.locator("td[title]"))
    capture(history, "trace-audit", f"業務操作履歴　{trace} の呼び出し開始と終了")
    page.get_by_label("操作", exact=True).select_option("invoke.end")
    page.get_by_role("button", name="絞り込む").click()
    expect(history.get_by_role("row").filter(has_text="invoke.start")).to_have_count(0)
    expect(history.get_by_role("row").filter(has_text="invoke.end")).to_contain_text(trace)


def test_provider_shortens_token_lifetime(portal_session: PortalSession) -> None:
    """商品の上限を短縮すると、再読込後も保存値が残り、発行条件では所属先と商品の短い方を示す。"""
    api, page, capture = portal_session
    owner, user, admin = (headers(api, role) for role in ("provider", "consumer", "admin"))
    asset, _, _ = approved(api, owner, user)
    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    open_product_page(page, "操作権限")
    page.get_by_role("button", name="アクセストークンの上限を設定").click()
    page.get_by_label("この範囲の上限（分）").fill("5")
    page.get_by_role("button", name="有効期限の上限を保存").click()
    expect(page.get_by_text("有効期限の上限を保存しました")).to_be_visible()
    data = {
        "name": "棚卸",
        "mode": "bearer",
        "kind": "personal",
        "project": "finance",
        "api_ids": [asset],
        "ttl_minutes": 6,
        "refresh_minutes": 2,
    }
    assert api.post("/api/credentials", headers=user, json=data).status_code == 422
    assert api.post("/api/credentials", headers=user, json={**data, "ttl_minutes": 5}).is_success
    capture(page, "api-limit", "提供者が商品に設定した有効期限の上限")

    api.put(
        "/api/credential-limits/units/finance", headers=admin, json={"max_minutes": 4}
    ).raise_for_status()
    browser = page.context.browser
    assert browser is not None
    consumer = browser.new_page(viewport={"width": 390, "height": 844})
    try:
        open_portal(api, consumer, "利用チーム")

        def confirm_effective_cap(minutes: int) -> None:
            navigate(consumer, "APIキー")
            consumer.get_by_role("link", name="APIキーを作成", exact=True).click()
            consumer.get_by_label("発行先プロジェクト").select_option("finance")
            confirm_credential_options(consumer)
            consumer.get_by_label("対象APIの選び方").select_option("selected")
            consumer.locator("#cred-api-list").get_by_label("在庫", exact=True).check()
            expect(consumer.get_by_label("トークンの有効期限（分）")).to_have_attribute(
                "max", str(minutes)
            )
            expect(consumer.locator("#cred-policy-cap")).to_have_text(
                f"この範囲で選べる有効期限　最長{minutes}分"
            )
            capture(
                consumer,
                f"effective-token-cap-{minutes}",
                f"所属先と商品の上限のうち短い{minutes}分を表示",
            )
            consumer.get_by_role("link", name="キャンセル", exact=True).click()

        confirm_effective_cap(4)
        page.get_by_label("この範囲の上限（分）").fill("3")
        with page.expect_response(
            lambda response: (
                response.request.method == "PUT"
                and urlsplit(response.url).path == f"/api/credential-limits/apis/{asset}"
            )
        ) as saved:
            page.get_by_role("button", name="有効期限の上限を保存").click()
        assert saved.value.ok
        expect(page.get_by_text("有効期限の上限を保存しました")).to_be_visible()
        page.reload()
        page.get_by_role("heading", level=1).wait_for()
        expect(page.get_by_role("link", name="操作権限", exact=True)).to_have_attribute(
            "aria-current", "page"
        )
        page.get_by_role("button", name="アクセストークンの上限を設定").click()
        expect(page.get_by_label("この範囲の上限（分）")).to_have_value("3")
        expect(
            page.get_by_text("対象APIと利用者の所属先に設定された上限のうち最も短い値", exact=False)
        ).to_be_visible()
        expect(
            page.get_by_text("発行済みのトークンにも次のAPI呼び出しから適用", exact=False)
        ).to_be_visible()
        expect(
            page.get_by_text(
                "発行から新しい上限以上の時間が経ったトークンでは呼び出せません", exact=False
            )
        ).to_be_visible()
        capture(page, "api-limit-reopened", "再読込した上限と、短縮時の発行済みトークンへの影響")
        confirm_effective_cap(3)
    finally:
        consumer.close()


def test_applicant_tracks_review(portal_session: PortalSession) -> None:
    """申請者が中間承認後の現在地と、条件変更により審査が終了した段階を確認できる。"""
    api, page, capture = portal_session
    owner, admin, user = (headers(api, role) for role in ("provider", "admin", "consumer"))
    steps = ["admin", "provider", "admin"]
    url, asset = publish(
        api, owner, {**FORM, "offers": {"sandbox": {"route": "custom", "steps": steps}}}
    )
    row = (
        api.post(
            url + "/requests",
            headers=user,
            json={"environment": "sandbox", "project": "finance", "reason": "棚卸"},
        )
        .raise_for_status()
        .json()
    )
    open_portal(api, page, "利用チーム")
    navigate(page, "自分の申請")
    expect(page.get_by_text("1/3段階　管理者")).to_be_visible()
    api.post(
        "/api/requests/" + row["id"],
        headers=admin,
        json={"action": "approve", "revision": row["revision"], "reason": "利用目的を確認"},
    ).raise_for_status()
    page.reload()
    expect(page.get_by_text("2/3段階　提供プロジェクトのメンバー")).to_be_visible()
    guide_page(page.get_by_text("2/3段階　提供プロジェクトのメンバー"), "status-1")
    page.get_by_text("承認経路", exact=True).click()
    table = page.get_by_role("table", name="承認経路", exact=True)
    expect(table.get_by_role("row")).to_have_count(4)
    expect(table.get_by_role("row").nth(1)).to_contain_text("承認済み")
    expect(table.get_by_role("row").nth(1)).to_contain_text("利用目的を確認")
    expect(table.get_by_role("row").nth(2).locator('[aria-current="step"]')).to_have_text("承認待ち")
    expect(table.get_by_role("row").nth(3)).to_contain_text("未到達")
    guide_page(table, "status-2")
    capture(page, "applicant-progress", "申請者が確認する全3段階の承認経路と2段階目の担当")

    api.put(
        url,
        headers=owner,
        params={"revision": asset["revision"]},
        json={**FORM, "offers": {"sandbox": {"route": "auto"}}},
    ).raise_for_status()
    page.reload()
    expect(page.get_by_text("判断理由　この環境の利用条件が変更されました")).to_be_visible(
        timeout=30_000
    )
    page.get_by_text("承認経路", exact=True).press("Enter")
    rows = table.locator("tbody tr")
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 900})
        for mode in ("light", "dark"):
            page.get_by_label("表示モード").select_option(mode)
            expect(page.locator("html")).to_have_attribute("data-mode", mode)
            expect(rows).to_have_count(3)
            expect(rows.nth(0)).to_contain_text("利用目的を確認")
            expect(rows.nth(1)).to_contain_text("提供プロジェクトのメンバー")
            ended = rows.nth(1).get_by_role("cell").nth(1)
            expect(ended).to_have_text("終了")
            ended.evaluate("cell => cell.scrollIntoView({block:'nearest',inline:'center'})")
            expect(ended).to_be_in_viewport(ratio=0.99)
            expect(rows.nth(2)).to_contain_text("未到達")
            expect(table).not_to_contain_text("承認待ち")
            capture(page, f"applicant-ended-{width}-{mode}", "条件変更で終了した段階と後続の未到達")


def test_notification_task_board(portal_session: PortalSession) -> None:
    """通知から公開承認依頼と問い合わせを開き、判断と回答が保存された列を確認する。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    asset = api.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + asset["id"]
    api.put(url + "/publication", params={"published": True}, headers=owner).raise_for_status()
    question = "利用開始日はいつですか"
    inquiry_id = "10000000000000000000000000000001"
    api.post(
        "/api/inquiries", headers=user, json={"inquiry_id": inquiry_id, "question": question}
    ).raise_for_status()
    open_portal(api, page, "管理者")
    bell = page.get_by_role("button", name=re.compile("通知を開く"))
    expect(bell).to_have_accessible_name("通知を開く（未読0件、要対応2件）")
    expect(page.locator("#task-count")).to_have_text("2")
    bell.press("Enter")
    expect(page.get_by_text("未読通知 0件")).to_be_visible()
    page.get_by_role("link", name="自分が対応できるタスク 2件").press("Enter")
    expect(page.get_by_label("審査タスクの表示")).to_have_value("actionable")
    scope = page.get_by_label("審査タスクの表示")
    scope.select_option("all")
    expect(scope).to_have_value("all")
    expect(page.get_by_role("link", name="通知一覧に戻る")).to_be_visible()
    navigate(page, "自分の申請")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/mine")
    expect(page.get_by_role("heading", name="自分の申請", exact=True)).to_be_visible()
    navigate(page, "自分の対応待ち")
    expect(page).to_have_url(str(api.base_url).rstrip("/") + "/#/tasks")
    filters = page.get_by_role("group", name="状態で絞り込み（このページの件数）")
    expect(filters.get_by_role("button", name=re.compile("要対応"))).to_contain_text("2件")
    pending = page.get_by_role("region", name="要対応", exact=True)
    done = page.get_by_role("region", name="完了", exact=True)
    approval = pending.get_by_role("article").filter(has_text="公開承認依頼")
    inquiry = pending.get_by_role("article").filter(has_text=question)
    detail = page.get_by_role("region", name="タスク詳細")
    expect(page.get_by_role("link", name="通知一覧に戻る")).to_have_count(0)
    expect(done).to_have_count(0)
    expect(approval).to_contain_text("申請者 provider")
    expect(approval.get_by_role("button")).to_have_count(1)
    expect(inquiry.get_by_label("回答")).to_have_count(0)
    capture(page, "pending-tasks", "状態別の表示件数と審査段階を確認できるタスクボード")
    approval.get_by_role("button").press("Enter")
    expect(detail).to_contain_text("管理者")
    review_url = page.url
    assert re.search(
        r"#/tasks/REV-[0-9a-f]{32}/publication/" + re.escape(asset["id"]) + r"$", review_url
    )
    browser = page.context.browser
    assert browser
    recipient = browser.new_page()
    try:
        recipient.goto(review_url)
        recipient.get_by_role("button", name="利用チーム", exact=True).click()
        expect(recipient.get_by_text("タスクが見つからないか、閲覧権限がありません。")).to_be_visible()
        expect(recipient.get_by_role("button", name="タスクキー・件名・リンクをコピー")).to_have_count(0)
    finally:
        recipient.close()
    detail.get_by_role("button", name="この段階を承認").click()
    expect(detail.get_by_label("判断理由")).to_be_focused()
    reason = detail.get_by_label("判断理由")
    reason.fill("仕様と接続先を確認")
    approve = detail.get_by_role("button", name="この段階を承認")
    writes = []
    page.on("request", lambda request: writes.append(request.url) if request.method == "POST" else None)
    page.once("dialog", lambda dialog: dialog.dismiss())
    with page.expect_event("dialog") as cancelled:
        approve.press("Enter")
    message = cancelled.value.message
    assert "公開承認依頼" in message and "仕様と接続先を確認" in message
    expect(approve).to_be_enabled()
    expect(approve).to_be_focused()
    expect(reason).to_have_value("仕様と接続先を確認")
    assert not writes
    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_event("dialog") as confirmed:
        detail.get_by_role("article").drag_to(
            detail.locator(".task-drop"), source_position={"x": 7, "y": 7}
        )
    assert confirmed.value.message == message
    expect(approval).to_have_count(0)
    done.get_by_role("button", name=re.compile("公開承認依頼")).click()
    expect(detail).to_contain_text("仕様と接続先を確認")
    expect(detail.locator(".task-drop")).to_have_count(0)
    page.get_by_role("link", name="タスクボードへ戻る").click()
    inquiry.get_by_role("button").click()
    detail.get_by_label("回答", exact=False).fill("本日から利用できます")
    detail.get_by_role("button", name="回答を送信").press("Enter")
    waiting = page.get_by_role("region", name="利用者確認待ち")
    waiting.get_by_role("button", name=re.compile(question)).click()
    expect(detail).to_contain_text("本日から利用できます")
    shared_url = page.url
    assert shared_url.endswith("/#/tasks/INQ-" + inquiry_id)
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    detail.get_by_role("button", name="タスクキー・件名・リンクをコピー").click()
    expect(page.get_by_text("✓ タスクキー・件名・リンクをコピーしました", exact=True)).to_be_visible()
    assert (
        page.evaluate("navigator.clipboard.readText()") == f"[INQ-{inquiry_id}] {question}\n{shared_url}"
    )
    expect(
        detail.get_by_role("button", name="回答を確認して完了"),
        message="[inquiry-confirmation-only-requester]",
    ).to_have_count(0)
    reader = browser.new_page()
    try:
        reader.goto(shared_url)
        reader.get_by_role("button", name="利用チーム", exact=True).click()
        expect(reader.get_by_role("region", name="タスク詳細")).to_contain_text(question)
        reader.reload()
        confirm = reader.get_by_role("button", name="回答を確認して完了")
        expect(confirm).to_be_visible(timeout=30_000)
        capture(reader, "own-inquiry-confirmation", "問い合わせた本人に回答と確認操作を表示")
        endpoint = f"/api/inquiries/{inquiry_id}/confirmation"
        with reader.expect_response(lambda response: response.url.endswith(endpoint)) as reply:
            confirm.click()
        assert reply.value.ok
        confirmed = reply.value.json()
        assert not confirmed["awaiting_confirmation"]
        expect(reader.get_by_role("region", name="完了", exact=True)).to_contain_text(question)
        assert api.put(endpoint, headers=user).raise_for_status().json() == confirmed
    finally:
        reader.close()
    page.reload()
    expect(detail).to_contain_text(question, timeout=30_000)
    page.get_by_role("link", name="タスクボードへ戻る").click()
    expect(done).to_contain_text("公開承認依頼", timeout=30000)
    expect(done).to_contain_text(question)
    expect(pending.get_by_role("article")).to_have_count(0)
    assert api.get(url, headers=owner).raise_for_status().json()["published"]
    assert (
        api.get("/api/inquiries", headers=user, params={"answered": True})
        .raise_for_status()
        .json()[0]["answer"]
        == "本日から利用できます"
    )
    capture(page, "completed-tasks", "再読込後の完了列に並ぶ公開承認依頼と確認済みの問い合わせ")
    tabs = page.get_by_role("navigation", name="タスクの表示")
    tabs.get_by_role("link", name="判断履歴", exact=True).press("Enter")
    history = page.get_by_role("region", name="自分の判断履歴", exact=True)
    expect(history).to_contain_text("公開申請を承認")
    expect(history).not_to_contain_text(question)
    history.get_by_role("button", name=re.compile("公開承認依頼")).press("Enter")
    expect(detail).to_contain_text("自分の判断　公開申請を承認")
    page.get_by_role("link", name="タスクボードへ戻る").click()
    expect(tabs.get_by_role("link", name="判断履歴")).to_have_attribute("aria-current", "page")


def test_assign_review_from_board(portal_session: PortalSession) -> None:
    """審査ボードで同僚を指名し、自分への引継ぎ後だけ本人が承認できる。"""
    api, page, capture = portal_session
    admin, owner, user = (headers(api, role) for role in ("admin", "provider", "consumer"))
    candidate = (
        api.post(
            "/api/members",
            headers=admin,
            json={"email": "colleague@example.test", "full_name": "審査 花子", "project": "supply"},
        )
        .raise_for_status()
        .json()
    )
    url, _ = publish(api, owner, FORM)
    api.post(
        url + "/requests",
        headers=user,
        json={"environment": "sandbox", "project": "finance", "reason": "検証"},
    ).raise_for_status()
    open_portal(api, page, "提供チーム")
    page.goto(str(api.base_url) + "/#/tasks")
    pending = page.get_by_role("region", name="要対応", exact=True)
    active = page.get_by_role("region", name="担当中")
    card = active.get_by_role("article")
    detail = page.get_by_role("region", name="タスク詳細")
    change = detail.get_by_role("button", name="担当者を変更")
    expect(pending.get_by_role("button", name="担当者を変更")).to_have_count(0)
    pending.get_by_role("article").get_by_role("button").click()
    expect(detail).to_contain_text("未割当")
    for width in (390, 1280):
        page.set_viewport_size({"width": width, "height": 800})
        expect(change).to_be_visible()
        assert change.evaluate("""el => {
            const box = el.getBoundingClientRect();
            const text = document.createRange();
            text.selectNodeContents(el);
            return text.getClientRects().length === 1 && box.left >= 0 &&
                box.right <= document.documentElement.clientWidth &&
                el.scrollWidth <= el.clientWidth;
        }""")
        if width == 390:
            capture(page, "mobile-task-detail", "幅390pxで一行に収まる担当者変更と利用審査の詳細")
    change.click()
    detail.get_by_label("担当者", exact=True).select_option(candidate["subject"])
    detail.get_by_role("button", name="担当を保存").click()
    expect(card).to_have_count(1)
    page.get_by_label("審査タスクの表示").select_option("mine")
    expect(card).to_have_count(0)
    page.get_by_label("審査タスクの表示").select_option("project/supply")
    card.get_by_role("button").click()
    expect(detail).to_contain_text("審査 花子")
    page.get_by_role("link", name="タスクボードへ戻る").click()
    expect(page.get_by_label("審査タスクの表示")).to_have_value("project/supply")
    expect(card.get_by_role("button")).to_be_focused()
    card.get_by_role("button").press("Enter")
    expect(detail.get_by_role("button", name="この段階を承認")).to_have_count(0)
    change.click()
    detail.get_by_label("担当者", exact=True).select_option("")
    detail.get_by_role("button", name="担当を保存").click()
    expect(pending.get_by_role("article"), message="[task-assignment-cleared]").to_have_count(1)
    pending.get_by_role("article").get_by_role("button").click()
    expect(detail, message="[task-assignment-cleared]").to_contain_text("未割当")
    capture(page, "review-unassigned", "担当を解除し、同じ利用審査が未割当に戻った状態")
    change.click()
    detail.get_by_label("担当者", exact=True).select_option("provider")
    detail.get_by_role("button", name="担当を保存").click()
    card.get_by_role("button").click()
    expect(detail).to_contain_text("自分の担当")
    capture(page, "assigned-review", "詳細画面で利用審査の内容と担当者を確認し、判断理由を入力できる")
    detail.get_by_label("判断理由").fill("提供条件を確認")
    page.once("dialog", lambda dialog: dialog.accept())
    detail.get_by_role("button", name="この段階を承認").click()
    page.get_by_role("region", name="完了", exact=True).get_by_role(
        "button", name=re.compile("利用承認依頼")
    ).click()
    expect(detail).to_contain_text("提供条件を確認")


def test_confirmation_page_boundary(portal_session: PortalSession) -> None:
    """古い確認待ちが初期表示され、完了のページ移動と回答確認を経ても正しい列に一度だけ現れる。"""
    from uuid import UUID

    api, page, capture = portal_session
    admin, user = headers(api, "admin"), headers(api, "consumer")
    for i in range(22):
        key = UUID(int=i + 1).hex
        api.post(
            "/api/inquiries", headers=user, json={"inquiry_id": key, "question": f"質問{i:02}"}
        ).raise_for_status()
        api.put(
            f"/api/inquiries/{key}/reply", headers=admin, json={"answer": "確認してください"}
        ).raise_for_status()
        if i:
            api.put(f"/api/inquiries/{key}/confirmation", headers=user).raise_for_status()
    page.add_init_script("""(() => {
        const original = window.fetch.bind(window);
        let delayHistory = true;
        let release;
        const inquiryReceived = new Promise(resolve => { release = resolve; });
        window.fetch = async (...args) => {
            const response = await original(...args);
            const path = new URL(response.url).pathname;
            if (path === "/api/inquiry-board") release();
            if (path === "/api/task-reviews" && delayHistory) {
                delayHistory = false;
                await inquiryReceived;
                await new Promise(resolve => setTimeout(resolve, 6500));
            }
            return response;
        };
    })();""")
    open_portal(api, page, "利用チーム")
    with page.expect_response(str(api.base_url) + "/api/inquiry-board?*") as snapshot:
        page.goto(str(api.base_url) + "/#/tasks")
    verify_board_snapshot(page, snapshot.value.json())
    waiting = page.get_by_role("region", name="利用者確認待ち", exact=True)
    completed = page.get_by_role("region", name="完了", exact=True)
    original = waiting.get_by_role("button", name=re.compile("質問00"))
    expect(original).to_be_visible(timeout=30000)
    expect(waiting).to_contain_text("確認待ち 1件")
    expect(completed.get_by_role("article")).to_have_count(20)
    completed.get_by_role("button", name="次へ").click()
    expect(completed.get_by_role("article")).to_have_count(1)
    expect(completed).to_contain_text("質問01")
    expect(original).to_be_visible()
    capture(page, "independent-inquiry-pages", "完了の2ページ目でも古い確認待ちが表示される")
    page.set_viewport_size({"width": 390, "height": 600})
    scope = page.get_by_label("審査タスクの表示")
    scope.select_option("mine")
    filters = page.get_by_role("group", name="状態で絞り込み（このページの件数）")
    completed_filter = filters.get_by_role("button", name=re.compile("^完了"))
    completed_filter.press("Enter")
    expect(completed_filter).to_have_attribute("aria-pressed", "true")
    expect(completed_filter).to_contain_text("1件")
    expect(waiting).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture(page, "mobile-task-filter", "完了の2ページ目に絞り、状態別の表示件数を確認する")
    card = completed.get_by_role("button", name=re.compile("質問01"))
    card.evaluate("el => el.scrollIntoView({block:'center'})")
    top = card.evaluate("el => el.getBoundingClientRect().top")
    assert page.evaluate("scrollY > 0")
    card.click()
    expect(page.get_by_role("region", name="タスク詳細")).to_contain_text("質問01")
    page.go_back()
    expect(card).to_be_focused()
    expect(scope).to_have_value("mine")
    expect(completed).to_contain_text("2ページ")
    assert abs(card.evaluate("el => el.getBoundingClientRect().top") - top) <= 2
    page.go_forward()
    expect(page.get_by_role("region", name="タスク詳細")).to_contain_text("質問01")
    page.get_by_role("link", name="タスクボードへ戻る").click()
    expect(card).to_be_focused()
    assert abs(card.evaluate("el => el.getBoundingClientRect().top") - top) <= 2
    expect(completed_filter).to_have_attribute("aria-pressed", "true")
    filters.get_by_role("button", name=re.compile("^利用者確認待ち")).click()
    original.click()
    page.get_by_role("button", name="回答を確認して完了").click()
    expect(waiting).to_contain_text("確認待ち 0件")
    expect(waiting.get_by_role("article")).to_have_count(0)
    expect(completed).to_have_count(0)
    filters.get_by_role("button", name="すべて").click()
    expect(completed.get_by_role("article")).to_have_count(2)
    expect(completed).to_contain_text("質問00")


def test_mobile_department_directory(portal_session: PortalSession) -> None:
    """幅320pxで部署が未登録・1件・複数件のとき、タブや一覧と作成操作の余白を保つ。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    page.set_viewport_size({"width": 320, "height": 800})
    open_portal(api, page, "管理者")
    page.goto(str(api.base_url) + "/#/departments")
    for count in (0, 1, 2):
        if count:
            api.put(
                f"/api/workspace/units/dept-{count}",
                headers=admin,
                json={"name": f"部署{count}", "kind": "department"},
            ).raise_for_status()
            page.reload()
        expect(page.get_by_text(f"全 {count} 件", exact=True)).to_be_visible(timeout=30000)
        control = page.get_by_role("link", name="部署を作成")
        below = (
            page.get_by_role("region", name="部署一覧")
            if count
            else page.get_by_text("部署は登録されていません。")
        )
        above = page.get_by_role("navigation", name="組織の表示", exact=True)
        tabs, create, content = (item.bounding_box() for item in (above, control, below))
        assert tabs and create and content
        assert create["y"] - tabs["y"] - tabs["height"] >= 16
        assert content["y"] - create["y"] - create["height"] >= 16
        assert create["x"] >= 0 and create["x"] + create["width"] <= 320
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if count == 1:
            capture(page, "mobile-department-directory", "幅320pxで1件の部署と作成操作を表示")


def test_compact_task_board(portal_session: PortalSession) -> None:
    """12件の要対応をスマホ幅で選べ、空の列も件数ボタンから確認できる。"""
    api, page, capture = portal_session
    user = headers(api, "consumer")
    for index in range(12):
        api.post(
            "/api/inquiries",
            headers=user,
            json={"inquiry_id": f"{index + 1:032x}", "question": f"確認したい作業 {index + 1}"},
        ).raise_for_status()
    open_portal(api, page, "管理者")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(str(api.base_url) + "/#/tasks")
    pending = page.get_by_role("region", name="要対応", exact=True)
    expect(pending.get_by_role("article")).to_have_count(12)
    expect(page.get_by_role("region", name="担当中", exact=True)).to_have_count(0)
    expect(page.get_by_role("link", name="通知一覧に戻る")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture(page, "compact-mobile", "要対応12件と空の状態を区別する390px幅のタスクボード")
    page.locator("#task-filter-担当中").press("Enter")
    expect(page.get_by_role("region", name="担当中", exact=True)).to_contain_text("タスクはありません")


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅の明色で専用詳細へ進む。"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅の暗色で専用詳細へ進む。")
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅の明色で一覧を左に残す。"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅の暗色で一覧を左に残す。")
        ),
    ),
)
def test_task_detail_keeps_paired_board(portal_session: PortalSession, width: int, mode: str) -> None:
    """一覧からの詳細は広幅で同じ一覧を残し、狭幅では詳細から選択とフォーカスを戻せる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    requests = []
    for suffix in ("first", "second"):
        name = f"合成棚卸 {suffix}"
        url, _ = publish(
            api,
            owner,
            {
                **FORM,
                "name": name,
                "slug": f"synthetic-stock-{suffix}",
                "offers": {"sandbox": {"route": "custom", "steps": ["provider"]}},
            },
        )
        request = (
            api.post(
                url + "/requests",
                headers=user,
                json={"environment": "sandbox", "project": "finance", "reason": f"確認理由 {suffix}"},
            )
            .raise_for_status()
            .json()
        )
        assert request["status"] == "pending"
        requests.append((name, request["id"], f"確認理由 {suffix}"))

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "提供チーム")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "自分の対応待ち")
    page.get_by_label("審査タスクの表示").select_option("actionable")
    lane_filter = page.locator("#task-filter-要対応")
    lane_filter.press("Enter")
    expect(lane_filter).to_have_attribute("aria-pressed", "true")
    lane = page.get_by_role("region", name="要対応", exact=True)
    first, second = [
        lane.get_by_role("button", name=re.compile(re.escape(name))) for name, _, _ in requests
    ]
    for card in (first, second):
        expect(card.locator(".task-kind")).to_have_text("利用承認依頼")
        expect(card.locator(".task-context")).to_contain_text("申請元 finance ／ 検証")
        expect(card.locator(".task-context")).to_contain_text(re.compile(r"\d+分前"))
        expect(card.locator(".task-owner")).to_contain_text(re.compile(r"第1段階 · (自分の担当|未割当)"))
    mutations = []
    page.on(
        "request",
        lambda item: (
            mutations.append(item.method)
            if "/api/" in item.url and item.method in {"POST", "PUT", "PATCH", "DELETE"}
            else None
        ),
    )

    first.press("Enter")
    detail = page.get_by_role("region", name="タスク詳細", exact=True)
    expect(detail.get_by_role("heading", name=requests[0][0], exact=True)).to_be_visible()
    for value in requests[0][1:]:
        expect(detail).to_contain_text(value)
    first_url = page.url
    assert "/#/tasks/REV-" in first_url and f"/access/{requests[0][1]}" in first_url
    panel = page.get_by_role("region", name="タスクボードの一覧", exact=True)
    if width == 1440:
        expect(panel, "[wide-task-pair]").to_be_visible()
        before, after = panel.bounding_box(), detail.bounding_box()
        assert before and after and before["x"] + before["width"] < after["x"]
        expect(first).to_have_attribute("aria-current", "page")
        capture(page, "task-pair", "一覧を左に残し、利用申請の詳細を右に表示")
        second.press("Enter")
        expect(detail.get_by_role("heading", name=requests[1][0], exact=True)).to_be_visible()
        expect(second).to_have_attribute("aria-current", "page")
        expect(first).not_to_have_attribute("aria-current", "page")
        current = second
        assert "/#/tasks/REV-" in page.url and f"/access/{requests[1][1]}" in page.url
    else:
        expect(panel).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        capture(page, "task-pair", "狭幅では一覧を隠し、利用申請の詳細を一列で表示")
        current = first
    detail_url = page.url
    page.get_by_role("link", name="タスクボードへ戻る").click()
    expect(page).to_have_url(re.compile(r"/#/tasks\?scope=actionable$"))
    expect(page.get_by_label("審査タスクの表示")).to_have_value("actionable")
    expect(lane_filter).to_have_attribute("aria-pressed", "true")
    expect(current).to_be_focused()
    page.go_forward()
    expect(page).to_have_url(detail_url)
    selected = requests[1 if width == 1440 else 0]
    expect(detail.get_by_role("heading", name=selected[0], exact=True)).to_be_visible()
    expect(detail).to_contain_text(selected[1])
    assert mutations == []

    browser = page.context.browser
    assert browser is not None
    direct = browser.new_page(viewport={"width": width, "height": 844})
    try:
        open_portal(api, direct, "提供チーム")
        direct.get_by_label("表示モード").select_option(mode)
        direct.goto(first_url)
        direct_detail = direct.get_by_role("region", name="タスク詳細", exact=True)
        expect(direct_detail.get_by_role("heading", name=requests[0][0], exact=True)).to_be_visible()
        expect(direct_detail).to_contain_text(requests[0][1])
        expect(direct.get_by_role("region", name="タスクボードの一覧", exact=True)).to_have_count(0)
        expect(direct.get_by_role("link", name="タスクボードへ戻る")).to_be_visible()
    finally:
        direct.close()


def test_provider_reviews_impact_before_saving(portal_session: PortalSession) -> None:
    """提供者は取消や失敗後の入力を保ち、再送で同じ編集を一度だけ更新できる。"""
    from yaml import safe_load

    from tests.support.catalog_journey import open_guide_action

    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    original = deepcopy(FORM)
    spec = original["spec"]
    spec["components"] = {
        "schemas": {"Inventory": {"type": "object", "properties": {"count": {"type": "integer"}}}}
    }
    spec["paths"]["/items"]["get"]["responses"]["200"]["content"] = {
        "application/json": {"schema": {"$ref": "#/components/schemas/Inventory"}}
    }
    spec["paths"]["/legacy"] = deepcopy(spec["paths"]["/items"])
    url, asset = publish(api, owner, original)
    for environment in ("sandbox", "production"):
        request = (
            api.post(
                url + "/requests",
                headers=user,
                json={"project": "finance", "environment": environment, "reason": "在庫確認"},
            )
            .raise_for_status()
            .json()
        )
        assert request["status"] == "pending"
        if environment == "sandbox":
            approved_request = api.post(
                "/api/requests/" + request["id"],
                headers=owner,
                json={"action": "approve", "revision": request["revision"], "reason": "確認済み"},
            )
            assert approved_request.raise_for_status().json()["status"] == "approved"

    def stored() -> dict[str, Any]:
        return api.get(url, headers=owner).raise_for_status().json()

    def statuses() -> dict[str, str]:
        requests = (
            api.get("/api/requests", headers=user, params={"asset_id": asset["id"]})
            .raise_for_status()
            .json()
        )
        return {row["environment"]: row["status"] for row in requests}

    initial = stored()
    before = {"sandbox": "approved", "production": "pending"}
    assert statuses() == before
    assert initial["published"]
    assert initial["access_counts"] == {"sandbox": {"approved": 1}, "production": {"pending": 1}}
    update = deepcopy(spec)
    update["info"]["version"] = "2.0"
    update["components"]["schemas"]["Inventory"]["properties"]["count"]["type"] = "string"
    del update["paths"]["/legacy"]
    update["paths"]["/health"] = deepcopy(spec["paths"]["/items"])
    update["paths"]["/items"]["get"]["parameters"] = [
        {"in": "query", "name": "sku", "required": True, "schema": {"type": "string"}, "example": "A"}
    ]

    writes: list[str] = []
    page.on(
        "request",
        lambda req: (
            writes.append(req.url) if req.method == "PUT" and urlsplit(req.url).path == url else None
        ),
    )
    open_portal(api, page, "提供チーム")
    open_guide_action(page, "公開中のAPIの説明や仕様を変更する", "提供するAPI")
    page.get_by_role("link", name="在庫", exact=True).click()
    page.get_by_role("button", name="内容を編集", exact=True).click()
    page.set_viewport_size({"width": 1440, "height": 900})
    description = page.locator("#summary")
    description_preview = page.get_by_text("説明のプレビュー", exact=True)
    draft_description = "## 検証中の説明\n\n- 棚卸し"
    description.fill(draft_description)
    description_preview.press("Enter")
    expect(page.get_by_role("heading", name="検証中の説明")).to_be_visible()
    definition = page.locator("#spec")
    edited = json.dumps(update)
    definition.fill(edited)
    release_note = page.locator("#release-note")
    release_note.fill("在庫番号を必須化")
    preview_impact = page.get_by_role("button", name="変更の影響を確認", exact=True)
    preview_impact.click()
    panel = page.locator("#listing-impact")
    expect(panel).not_to_be_empty()
    rows = panel.inner_text().splitlines()
    counts = {
        "基本版（検証）　終了する利用権 1件・審査中の申請 0件",
        "本番　終了する利用権 0件・審査中の申請 1件",
    }
    assert {line for line in rows if "終了する利用権" in line} == counts, (
        "[listing-preview-environment-counts] 利用権と審査中の申請の環境別件数が異なります"
    )
    differences = {"追加：GET /health", "削除：GET /legacy", "変更：GET /items"}
    assert differences <= set(rows)
    warning = "既存呼び出しへの注意：GET /items の必須入力追加：query.sku"
    assert warning in rows, "[listing-preview-required-input] 必須入力の追加が表示されません"
    model_warning = "既存呼び出しへの注意：GET /items の型変更：応答200.application/json.count"
    assert model_warning in rows, "[listing-preview-model-type] 参照先モデルの型変更が表示されません"
    assert not writes and stored() == initial, "影響の確認だけでは公開版や利用権を変更しません"
    capture(page, "environment-impact", "保存前に表示された検証・本番の終了件数とOpenAPI差分")

    save = page.get_by_role("button", name="変更を保存", exact=True)
    for width in (1440, 390):
        page.set_viewport_size({"width": width, "height": 900})
        # ナビの開閉を反映した同じ描画状態で、入力と確認の位置を測る。
        expect(page.get_by_role("button", name="ナビゲーション", exact=True)).to_have_attribute(
            "aria-expanded", "true" if width > 780 else "false"
        )
        for control, confirmation in ((description, description_preview), (preview_impact, panel)):
            left, right = control.evaluate(
                "(control, confirmation) => [control, confirmation].map(el => el.getBoundingClientRect().toJSON())",
                confirmation.element_handle(),
            )
            assert min(left["width"], left["height"], right["width"], right["height"]) > 0
            assert (
                right["x"] > left["x"] and right["y"] < left["y"] + left["height"]
                if width == 1440
                else abs(right["x"] - left["x"]) < 1 and right["y"] >= left["y"] + left["height"]
            ), (
                f"[listing-preview-two-panes] {width}pxでは入力欄と確認を想定の位置に配置します"
                f"（入力：{left}、確認：{right}）"
            )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert save.locator("..").evaluate("(el) => getComputedStyle(el).gap") == "16px"
        page.once("dialog", lambda dialog: dialog.dismiss())
        with page.expect_event("dialog") as cancelled:
            save.press("Enter")
        assert counts | differences | {warning, model_warning, "保存しますか？"} <= set(
            cancelled.value.message.splitlines()
        )
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        expect(save, "[listing-cancel-restores-focus] 取消後は保存操作へ戻る").to_be_focused()
        # 入力は検証後にYAMLへ整形されるため、元の文字列でなく定義の内容を比べる。
        assert safe_load(definition.input_value()) == update
        expect(release_note).to_have_value("在庫番号を必須化")
        expect(description).to_have_value(draft_description)
        expect(page.get_by_role("heading", name="検証中の説明")).to_be_visible()
        assert statuses() == before
        assert not writes and stored() == initial, "保存を取り消した後は公開版や利用権を維持します"
        capture(
            page, f"editor-keep-{width}", f"{width}px幅で保存を取り消し、入力と確認を保持した編集画面"
        )

    held: list[Route] = []
    endpoint = re.compile(re.escape(str(api.base_url).rstrip("/") + url) + r"(?:\?.*)?$")

    failed_payloads: list[object] = []
    failure_text = "保存できませんでした。時間をおいて再度お試しください。"

    def fail_before_write(pending: Route) -> None:
        if pending.request.method == "PUT":
            failed_payloads.append(pending.request.post_data_json)
            pending.fulfill(status=503, json={"detail": failure_text})
        else:
            pending.continue_()

    editor_hash = page.evaluate("location.hash")
    page.route(endpoint, fail_before_write)
    page.once("dialog", lambda dialog: dialog.accept())
    try:
        with page.expect_response(
            lambda response: (
                endpoint.fullmatch(response.url) is not None and response.request.method == "PUT"
            )
        ) as rejected:
            save.press("Enter")
        assert rejected.value.status == 503
        expect(page.get_by_role("alert")).to_have_text(failure_text)
        expect(save).to_be_enabled()
        expect(save).not_to_have_attribute("aria-busy", "true")
        expect(save).to_be_focused()
        assert page.evaluate("location.hash") == editor_hash
        expect(description).to_have_value(draft_description)
        expect(release_note).to_have_value("在庫番号を必須化")
        assert safe_load(definition.input_value()) == update, "[listing-error-keeps-input]"
        assert len(writes) == len(failed_payloads) == 1 and stored() == initial
        assert statuses() == before
        capture(page, "editor-save-retry", "保存の失敗を表示し、同じ入力で再試行できる画面")
    finally:
        page.unroute(endpoint, fail_before_write)

    def hold_first_save(pending: Route) -> None:
        if pending.request.method == "PUT" and not held:
            held.append(pending)
        else:
            pending.continue_()

    page.route(endpoint, hold_first_save)
    page.once("dialog", lambda dialog: dialog.accept())
    with page.expect_request(
        lambda req: endpoint.fullmatch(req.url) is not None and req.method == "PUT"
    ):
        save.click()
    try:
        expect(save, "[listing-save-disabled] 更新の応答待ちには同じ保存を操作できない").to_be_disabled()
        expect(save).to_have_attribute("aria-busy", "true")
        assert len(held) == 1 and len(writes) == 2
        assert held[0].request.post_data_json == failed_payloads[0]
        target = save.bounding_box()
        assert target is not None
        page.mouse.dblclick(target["x"] + target["width"] / 2, target["y"] + target["height"] / 2)
        assert len(writes) == 2 and stored() == initial
        capture(page, "editor-save-busy", "応答待ちに保存を押し直しても送信が増えない画面")
    finally:
        if held:
            held[0].continue_()
        page.unroute(endpoint, hold_first_save)
    expect(
        page.get_by_text("下書きを保存しました。仕様を確認して公開してください。", exact=True)
    ).to_be_visible()
    saved = stored()
    assert len(writes) == 2
    assert not saved["published"] and saved["revision"] > initial["revision"]
    assert saved["spec"] == update and saved["summary"] == draft_description
    assert saved["access_counts"] == {}
    assert statuses() == {"sandbox": "revoked", "production": "rejected"}


def test_unregistered_notice_recipient_shows_project_id(portal_session: PortalSession) -> None:
    """名称未登録の実宛先を、管理者と提供者が表示から識別して同じプロジェクトを選べる。"""
    api, admin_page, capture = portal_session
    owner, consumer = (headers(api, persona) for persona in ("provider", "consumer"))
    asset, _, _ = approved(api, owner, consumer)
    browser = admin_page.context.browser
    assert browser is not None
    provider_page = browser.new_page()
    try:
        for page, role, field, expected, label, point in (
            (
                admin_page,
                "管理者",
                "送信先",
                "finance",
                "名称未登録（finance）",
                "notice-admin-project-fallback",
            ),
            (
                provider_page,
                "提供チーム",
                "送信先のAPIと利用プロジェクト",
                f"{asset}/finance/sandbox",
                "在庫 · 名称未登録（finance） · 検証",
                "notice-provider-project-fallback",
            ),
        ):
            open_portal(api, page, role)
            navigate(page, "通知")
            page.get_by_role("link", name="利用者に通知を送る", exact=True).click()
            recipient = page.get_by_label(field, exact=True)
            expect(recipient).to_be_visible()
            option = recipient.locator(f'option[value="{expected}"]')
            assert option.text_content() == label, f"[{point}] 宛先の識別子を表示していません"
            assert recipient.select_option(label=label) == [expected]
            expect(recipient).to_have_value(expected)
            capture(page, point, "名称未登録のプロジェクトを識別して送信先を選ぶ画面")
    finally:
        provider_page.close()


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390pxの明色で通知を確認する。"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390pxの暗色で通知を確認する。")
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("1280pxの明色で通知を確認する。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("1280pxの暗色で通知を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440pxの明色で通知を確認する。"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440pxの暗色で通知を確認する。")
        ),
    ),
)
def test_notification_read_state_is_personal(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """管理者の通知を同じプロジェクトの二人が受け、一人の既読操作はもう一人に影響しない。"""
    api, admin, capture = portal_session
    credential = headers(api, "admin")
    project = "notice-read-team"
    api.put(
        f"/api/workspace/units/{project}",
        headers=credential,
        json={"name": "通知確認チーム", "kind": "project"},
    ).raise_for_status()
    for subject in ("consumer", "provider"):
        api.put(
            "/api/workspace/memberships",
            headers=credential,
            json={"subject": subject, "unit_id": project},
        ).raise_for_status()

    viewport = {"width": width, "height": 940}
    admin.set_viewport_size(viewport)
    open_portal(api, admin, "管理者")
    admin.get_by_label("表示モード").select_option(mode)
    expect(admin.locator("html")).to_have_attribute("data-mode", mode)
    navigate(admin, "通知")
    titles = ("全体通知の案内", "通知確認チームの案内")
    for recipient, title in zip(("*", project), titles, strict=True):
        admin.get_by_role("link", name="利用者に通知を送る", exact=True).click()
        destination = admin.get_by_label("送信先", exact=True)
        destination.select_option(recipient)
        subject = admin.get_by_label("件名", exact=True)
        subject.fill(title)
        message = "合成の確認用通知です。"
        admin.get_by_label("お知らせ本文").fill(message)
        send = admin.get_by_role("button", name="通知を送信", exact=True)
        if recipient == project:
            expect(destination.locator("option:checked")).to_have_text("通知確認チーム")
            expect(subject).to_have_value(title)
        with admin.expect_response(
            lambda response: (
                response.request.method == "POST" and urlsplit(response.url).path == "/api/notifications"
            )
        ) as sent:
            send.click()
        assert sent.value.status == 201
        assert sent.value.request.post_data_json == {
            "asset_id": "",
            "project": recipient,
            "title": title,
            "body": message,
        }
        success = admin.get_by_text("通知を送信しました", exact=True)
        expect(success).to_be_visible()

    browser = admin.context.browser
    assert browser is not None
    first, second = (browser.new_page(viewport=viewport) for _ in range(2))
    try:
        for page, role in ((first, "利用チーム"), (second, "提供チーム")):
            open_portal(api, page, role)
            page.get_by_label("表示モード").select_option(mode)
            expect(page.locator("html")).to_have_attribute("data-mode", mode)
            page.get_by_role("button", name=re.compile(r"^通知を開く（未読2件")).click()
            expect(page.get_by_text("未読通知 2件", exact=True)).to_be_visible()
            for title in titles:
                notice = page.get_by_role("row").filter(has_text=title)
                expect(notice.get_by_role("cell", name="未読", exact=True)).to_be_visible()

        first_notice = first.get_by_role("row").filter(has_text=titles[1])
        expect(first_notice).to_contain_text("合成の確認用通知です。")
        first_notice.get_by_role("button", name="既読にする", exact=True).click()
        expect(
            first_notice.get_by_role("cell", name="既読", exact=True),
            "[notice-own-read-display] 既読操作後に本人の通知行を更新する",
        ).to_be_visible()
        expect(first.get_by_text("未読通知 1件", exact=True)).to_be_visible()
        expect(first.get_by_role("button", name=re.compile(r"^通知を開く（未読1件"))).to_be_visible()

        second.reload()
        other_notice = second.get_by_role("row").filter(has_text=titles[1])
        expect(other_notice.get_by_role("cell", name="未読", exact=True)).to_be_visible()
        expect(second.get_by_text("未読通知 2件", exact=True)).to_be_visible()
        capture(first, "notification-own-read", "本人のみ既読になり、未読は1件に減る")
        capture(second, "notification-other-unread", "別の受信者では同じ通知が未読のまま")
    finally:
        first.close()
        second.close()


def test_dashboard_recovers_after_metrics_only_failure(portal_session: PortalSession) -> None:
    """メトリクスの取得だけ失敗しても件数とログを読み、同じ画面で再読み込みできる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    _, _, invoke = approved(api, owner, user)
    api.get(invoke, headers=invocation_headers(api, user)).raise_for_status()
    open_portal(api, page, "利用チーム")
    metrics = "**/api/metrics?minutes=60"
    page.route(
        metrics,
        lambda route: route.fulfill(status=503, json={"detail": "一時的に集計できません"}),
        times=1,
    )
    navigate(page, "利用状況")
    warning = page.get_by_text("メトリクスを取得できませんでした。", exact=True)
    retry = page.get_by_role("button", name="利用状況を再読み込み", exact=True)
    expect(warning).to_be_visible()
    for label, count in (
        ("直近24時間の呼び出し", "1"),
        ("直近24時間のエラー", "0"),
        ("承認待ち", "0"),
        ("利用中の契約", "1"),
    ):
        expect(
            page.locator(".stat").filter(has=page.get_by_text(label, exact=True)).locator("strong"),
            message="[dashboard-counts-retained]",
        ).to_have_text(count)
    recent = page.locator(".recent-call")
    expect(recent, message="[dashboard-recent-retained]").to_contain_text("GET /items")
    capture(
        page, "dashboard-metrics-unavailable", "集計だけが取得できない間も件数と直近の呼び出しを表示"
    )
    with page.expect_response(
        lambda response: response.url.endswith("/api/metrics?minutes=60")
    ) as updated:
        expect(retry, message="[dashboard-retry-available]").to_be_visible()
        retry.click()
    assert updated.value.ok
    expect(page.locator(".time-chart"), message="[dashboard-recovered]").to_be_visible()
    expect(warning).to_have_count(0)
    expect(retry).to_have_count(0)
    expect(recent).to_contain_text("GET /items")
    capture(
        page, "dashboard-metrics-recovered", "再読み込み後、件数と履歴を保って呼び出し件数の推移を表示"
    )


def test_metrics_open_latest_matching_log_window(portal_session: PortalSession) -> None:
    """エラー件数または応答時間で調査先を決め、同値なら記録のある直近の枠を開く。"""
    api, page, capture = portal_session
    open_portal(api, page, "利用チーム")
    query = re.compile(r"/api/metrics\?")
    end = "2026-11-20T00:17:00Z"
    rows = [(0, 3, 2, 1, 450), (5, 3, 2, 0, 150), (10, 4, 1, 0, 500), (15, 1, 0, 0, 500)]

    def metrics_response(body: dict[str, Any]) -> Callable[[Route], None]:
        return lambda route: route.fulfill(json=body)

    for case in ("errors", "latency", "empty"):
        points = [
            {
                "at": f"2026-11-20T00:{minute:02d}:00Z",
                "calls": calls,
                "errors": errors if case == "errors" else 0,
                "denied": denied if case == "errors" else 0,
                "max_ms": maximum,
            }
            for minute, calls, errors, denied, maximum in rows
            if case != "empty"
        ]
        start = "2026-11-19T23:55:00Z" if case == "errors" else "2026-11-20T00:00:00Z"
        if case == "errors":
            points.insert(0, {"at": start, "calls": 0, "errors": 0, "denied": 0, "max_ms": 0})
        payload = {"start": start, "end": end, "minutes": 5, "points": points}
        page.route(query, metrics_response(payload), times=1)
        navigate(page, "メトリクス")
        expect(page.get_by_role("heading", name="選択期間の呼び出し結果")).to_be_visible()
        logs = page.get_by_role("button", name="この時間帯のログを開く", exact=True)
        if case == "empty":
            expect(
                page.get_by_text("この期間に呼び出しの記録はありません。", exact=False)
            ).to_contain_text("期間や詳細条件を変更して、もう一度お試しください。")
            expect(logs).to_have_count(0)
            capture(page, "metrics-empty-window", "呼び出しが記録されていない場合の案内")
            continue
        is_errors = case == "errors"
        if is_errors:
            page.get_by_label("表示指標").select_option("errors")
            page.get_by_label("集計間隔").select_option("5")
            page.route(query, metrics_response(payload), times=1)
            page.get_by_role("button", name="条件を適用", exact=True).click()
            expect(page.get_by_role("heading", name="エラー件数", exact=True)).to_be_visible()
            bars = page.locator(".time-bar")
            expect(bars.first).to_have_text("—")
            expect(bars.last).to_have_text("0")
            expect(bars.first).to_have_accessible_name(re.compile("呼び出しなし$"))
            expect(bars.last).to_have_accessible_name(re.compile("エラー件数 0$"))
            page.get_by_text("データを表で確認", exact=True).click()
            expect(page.locator(".table-scroll tbody td:nth-child(2)")).to_have_text(
                ["呼び出しなし", "2", "2", "1", "0"]
            )
            capture(page, "metrics-idle-and-zero", "呼び出しなしとエラー0件の時間帯")
            page.get_by_text("データを表で確認", exact=True).click()
            expect(page.locator(".table-scroll tbody")).not_to_be_visible()
        for label, count in (
            ("呼び出し", "11 件"),
            ("エラー（HTTP 400以上）", "5 件" if is_errors else "0 件"),
            ("エラーのうち拒否（401・403・429）", "1 件" if is_errors else "0 件"),
            ("最大応答時間", "500 ms"),
        ):
            expect(
                page.locator(".stat").filter(has=page.get_by_text(label, exact=True)).locator("strong")
            ).to_have_text(count)
        title = "エラーが最も多い時間帯" if is_errors else "応答に最も時間がかかった時間帯"
        expect(page.get_by_role("heading", name=title)).to_be_visible()
        minute_from, minute_to = ("05", "10") if is_errors else ("15", "17")
        detail = "エラー 2 件" if is_errors else "最大応答時間 500 ms"
        expect(
            page.get_by_text(re.compile(f"09:{minute_from}:00.* ～ .*09:{minute_to}:00.* · {detail}")),
            message="[metrics-latest-tied-window]",
        ).to_be_visible()
        capture(page, f"metrics-{case}-window", title)
        with page.expect_request(lambda req: "/api/access-logs?" in req.url) as requested:
            logs.click()
        filters = parse_qs(urlsplit(requested.value.url).query)
        assert filters["start"] == [f"2026-11-20T00:{minute_from}:00+00:00"]
        assert filters["end"] == [f"2026-11-20T00:{minute_to}:00+00:00"]
        expect(page.get_by_role("heading", level=1, name="アクセスログ", exact=True)).to_be_visible()


def assert_log_columns(
    table: Locator, expected: list[str], capture: Callable[[Page | Locator, str, str], None]
) -> None:
    """390pxで表だけを右端へ動かして戻し、列見出しと全行の位置・IDを照合する。"""
    region = table.page.get_by_role("region", name="アクセスログ一覧")
    original = table.get_by_role("link").all_text_contents()
    assert sorted(original) == sorted(expected), "[log-column-ids]"
    for right in (False, True, False):
        offset = region.evaluate(
            "(el, end) => { el.scrollLeft = end ? el.scrollWidth : 0; return el.scrollLeft; }", right
        )
        assert offset > 0 if right else offset == 0, "[log-table-scroll]"
        assert table.page.evaluate(
            "scrollX === 0 && document.documentElement.scrollWidth <= innerWidth"
        ), "[log-page-width]"
        assert table.evaluate("""el => {
            const headers = [...el.tHead.rows[0].cells];
            const bounds = cell => cell.getBoundingClientRect();
            return [...el.tBodies[0].rows].every(row => row.cells.length === headers.length &&
                headers.every((header, i) => {
                    const a = bounds(header), b = bounds(row.cells[i]);
                    return header.scope === 'col' && Math.abs(a.left - b.left) < 1 && Math.abs(a.right - b.right) < 1;
                }));
        }"""), "[log-column-alignment]"
        column = table.get_by_role("columnheader", name="リクエストID", exact=True)
        index = column.evaluate("el => el.cellIndex + 1")
        ids = table.locator(f"tbody td:nth-child({index}) a").all_text_contents()
        assert ids == original, "[log-column-order]"
        if right:
            expect(column).to_be_in_viewport(ratio=1)
            capture(table.page, "log-request-column", "390pxで横に移動したアクセスログのリクエストID列")


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で専用詳細と一覧復帰を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で専用詳細と一覧復帰を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("広幅・明色で取得済み一覧と選択した詳細を並べる。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("広幅・暗色で取得済み一覧と選択した詳細を並べる。"),
        ),
    ),
)
def test_audit_detail_keeps_paired_history(portal_session: PortalSession, width: int, mode: str) -> None:
    """監査担当が一覧の記録を選び、同じ条件とページに選択した行のフォーカスを戻せる。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    _, _, invocation = approved(api, owner, user)
    credentials = invocation_headers(api, user)
    traces = {
        api.get(invocation, headers=credentials).raise_for_status().headers["x-request-id"]
        for _ in range(22)
    }
    assert len(traces) == 22
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "監査担当")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "監査履歴")
    page.get_by_role("button", name="詳細条件", exact=True).click()
    status = page.locator("#f-status")
    status.select_option("200")
    page.get_by_role("dialog").get_by_role("button", name="条件を適用").click()
    expect(page.locator(".active-filters")).to_contain_text("HTTP 200")
    table = page.get_by_role("table", name="監査履歴一覧", exact=True)
    expect(table.locator("tbody tr")).to_have_count(20)
    page.get_by_role("button", name="2", exact=True).click()
    rows = table.locator("tbody [data-list-row]")
    expect(rows).to_have_count(2)
    selected = rows.all_text_contents()
    assert len(set(selected)) == 2 and set(selected) <= traces
    expect(page.get_by_text("21～22件", exact=True)).to_be_visible()

    reads = []
    page.on("request", lambda item: reads.append(urlsplit(item.url).path))
    rows.first.press("Enter")
    detail = page.get_by_role("table", name="呼び出しの詳細", exact=True)
    expect(detail.get_by_text(selected[0], exact=True)).to_be_visible()
    expect(detail).to_contain_text("HTTP 200")
    first_url = page.url
    panel = page.get_by_role("region", name="選択できる監査履歴")
    if width == 1440:
        assert panel.is_visible(), "[wide-audit-pair] 取得済み監査一覧が表示されていません"
        before, after = panel.bounding_box(), detail.bounding_box()
        assert before and after and before["x"] + before["width"] < after["x"]
        assert panel.get_by_role("link").all_text_contents() == selected
        expect(panel.get_by_role("link", name=selected[0], exact=True)).to_have_attribute(
            "aria-current", "page"
        )
        capture(page, "audit-pair", "二ページ目の監査記録と選んだ呼び出しの詳細")
        chosen = selected[1]
        second = panel.get_by_role("link", name=chosen, exact=True)
        second.press("Enter")
        expect(detail.get_by_text(chosen, exact=True)).to_be_visible()
        expect(second).to_have_attribute("aria-current", "page")
        expect(panel.get_by_role("link", name=selected[0], exact=True)).not_to_have_attribute(
            "aria-current", "page"
        )
    else:
        expect(panel).to_be_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        capture(page, "audit-pair", "狭幅では選んだ呼び出しだけの専用詳細")
        chosen = selected[0]
    assert reads.count("/api/access-logs") == 0
    assert reads.count("/api/access-logs/detail") == (2 if width == 1440 else 1)
    page.get_by_role("link", name="監査履歴一覧へ戻る", exact=True).click()
    expect(page).to_have_url(re.compile(r"/#/audit-logs$"))
    expect(page.get_by_text("21～22件", exact=True)).to_be_visible()
    expect(status).to_have_value("200")
    expect(table.get_by_role("link", name=chosen, exact=True)).to_be_focused()
    page.get_by_label("照合するリクエストID").fill(chosen)
    page.get_by_role("button", name="IDで検索").click()
    expect(rows).to_have_text([chosen])

    browser = page.context.browser
    assert browser is not None
    direct = browser.new_page(viewport={"width": width, "height": 844})
    try:
        open_portal(api, direct, "監査担当")
        direct.get_by_label("表示モード").select_option(mode)
        direct_reads = []
        direct.on("request", lambda item: direct_reads.append(urlsplit(item.url).path))
        direct.goto(first_url)
        expect(
            direct.get_by_role("table", name="呼び出しの詳細").get_by_text(selected[0], exact=True)
        ).to_be_visible()
        expect(direct.locator(".paired-list")).to_have_count(0)
        expect(direct.get_by_role("link", name="監査履歴一覧へ戻る", exact=True)).to_be_visible()
        assert direct_reads.count("/api/access-logs") == 0
    finally:
        direct.close()


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅・暗色で監査履歴へ戻る。")
        ),
        pytest.param(
            1440, "light", id="wide-light", marks=pytest.mark.case_detail("広幅・明色で監査履歴へ戻る。")
        ),
    ),
)
def test_audit_list_retries_return(portal_session: PortalSession, width: int, mode: str) -> None:
    """監査履歴の一時障害後は同じ行へ、成功応答が空の場合は一覧見出しへ戻る。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    _, _, invocation = approved(api, owner, user)
    credentials = invocation_headers(api, user)
    traces = {
        api.get(invocation, headers=credentials).raise_for_status().headers["x-request-id"]
        for _ in range(22)
    }
    assert len(traces) == 22
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "監査担当")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "監査履歴")
    page.get_by_role("button", name="詳細条件", exact=True).click()
    status = page.locator("#f-status")
    status.select_option("200")
    page.get_by_role("dialog").get_by_role("button", name="条件を適用").click()
    expect(page.locator(".active-filters")).to_contain_text("HTTP 200")
    table = page.get_by_role("table", name="監査履歴一覧", exact=True)
    expect(table.locator("tbody tr")).to_have_count(20)

    def audit_list(url: str) -> bool:
        target = urlsplit(url)
        return target.path == "/api/access-logs" and parse_qs(target.query).get("scope") == ["audit"]

    with page.expect_response(lambda response: audit_list(response.url)) as second:
        page.get_by_role("button", name="2", exact=True).click()
    assert second.value.ok
    query = parse_qs(urlsplit(second.value.url).query, keep_blank_values=True)
    assert query["offset"] == ["20"] and query["status"] == ["200"]
    ids = [row["request_id"] for row in second.value.json()]
    assert len(ids) == 2 and set(ids) <= traces
    rows = table.locator("tbody [data-list-row]")
    expect(rows).to_have_text(ids)
    region = page.get_by_role("region", name="監査履歴一覧", exact=True)
    selected = rows.first
    selected.focus()
    left = region.evaluate("el => el.scrollLeft")
    if width == 390:
        assert left > 0
    detail = page.get_by_role("table", name="呼び出しの詳細", exact=True)
    back = page.get_by_role("link", name="監査履歴一覧へ戻る", exact=True)

    def return_response(status_code: int, payload: object) -> None:
        def supply(route: Route) -> None:
            assert parse_qs(urlsplit(route.request.url).query, keep_blank_values=True) == query
            route.fulfill(status=status_code, json=payload)

        page.route(audit_list, supply, times=1)
        with page.expect_response(lambda response: audit_list(response.url)) as returned:
            back.press("Enter")
        assert returned.value.status == status_code

    selected.press("Enter")
    expect(detail.get_by_text(ids[0], exact=True)).to_be_visible()
    return_response(503, {"detail": "合成の一時障害"})
    failure = page.get_by_text("ログを取得できませんでした。", exact=True)
    empty = page.get_by_text("条件に一致するアクセスログはありません。", exact=True)
    retry = page.get_by_role("button", name="再読み込み", exact=True)
    expect(failure).to_be_visible()
    expect(empty).to_have_count(0)
    expect(table).to_have_count(0)
    capture(page, "audit-list-retry-error", "監査履歴の一時障害を検索0件と区別する")
    with page.expect_response(lambda response: audit_list(response.url)) as loaded:
        retry.press("Enter")
    assert (
        loaded.value.ok and parse_qs(urlsplit(loaded.value.url).query, keep_blank_values=True) == query
    )
    expect(status).to_have_value("200")
    expect(page.get_by_text("21～22件", exact=True)).to_be_visible()
    expect(rows).to_have_text(ids)
    expect(selected, "[audit-list-retry-focus]").to_be_focused()
    assert region.evaluate("el => el.scrollLeft") == left and page.evaluate("scrollX") == 0
    capture(page, "audit-list-retry-returned", "同じ検索条件と二ページ目の選択へフォーカスを戻す")

    selected.press("Enter")
    expect(detail.get_by_text(ids[0], exact=True)).to_be_visible()
    return_response(200, [])
    expect(empty).to_be_visible()
    expect(failure).to_have_count(0)
    expect(retry).to_have_count(0)
    expect(table).to_have_count(0)
    expect(page.get_by_role("heading", level=1, name="監査履歴", exact=True)).to_be_focused()


def test_inventory_detail_keeps_selected_results(portal_session: PortalSession) -> None:
    """提供者が取得済みの提供一覧から同じ商品詳細を開き、元の行に戻れる。"""
    api, page, capture = portal_session
    owner = headers(api, "provider")
    for name, slug in (
        ("照合倉庫 A", "paired-warehouse-a"),
        ("照合倉庫 B", "paired-warehouse-b"),
        ("別の配送", "paired-shipping"),
    ):
        api.post(
            "/api/apis", headers=owner, json={**FORM, "name": name, "slug": slug}
        ).raise_for_status()
    page.set_viewport_size({"width": 1440, "height": 844})
    open_portal(api, page, "提供チーム")
    navigate(page, "提供するAPI")
    search = page.get_by_role("textbox", name="キーワードで検索", exact=True)
    search.fill("照合倉庫")
    search.press("Enter")
    table = page.get_by_role("table", name="API一覧", exact=True)
    choices = table.locator("tbody .asset-title")
    expect(choices).to_have_count(2)
    names = choices.all_text_contents()
    paths = choices.evaluate_all("links => links.map(link => link.getAttribute('href'))")
    assert set(names) == {"照合倉庫 A", "照合倉庫 B"}
    assert len(set(paths)) == 2 and all(path.startswith("#/api/") for path in paths)
    origin = page.url
    reads = []
    page.on("request", lambda req: reads.append(urlsplit(req.url).path))
    choices.first.press("Enter")
    expect(page.get_by_role("heading", name=names[0], exact=True, level=1)).to_be_visible()
    expect(page).to_have_url(re.compile(re.escape(paths[0]) + "$"))
    side = page.get_by_role("navigation", name="提供するAPIの一覧", exact=True)
    expect(side, "[inventory-paired-detail]").to_be_visible()
    assert side.get_by_role("link").all_text_contents() == names
    expect(side.get_by_role("link", name=names[0], exact=True)).to_have_attribute("aria-current", "page")
    before, after = side.bounding_box(), page.locator(".catalog-detail-main").bounding_box()
    assert before and after and before["x"] + before["width"] <= after["x"]
    side.get_by_role("link", name=names[1], exact=True).press("Enter")
    expect(page.get_by_role("heading", name=names[1], exact=True, level=1)).to_be_visible()
    expect(page).to_have_url(re.compile(re.escape(paths[1]) + "$"))
    expect(side.get_by_role("link", name=names[1], exact=True)).to_have_attribute("aria-current", "page")
    expect(side.get_by_role("link", name=names[0], exact=True)).not_to_have_attribute(
        "aria-current", "page"
    )
    assert "/api/catalog-page" not in reads
    capture(page, "inventory-detail-wide", "提供するAPIの同じ取得結果と選んだ商品を横に表示")
    back = page.get_by_role("link", name="提供するAPIへ戻る", exact=True)
    back.press("Enter")
    expect(page).to_have_url(origin)
    expect(search).to_have_value("照合倉庫")
    expect(choices).to_have_text(names)
    expect(table.get_by_role("link", name=names[1], exact=True)).to_be_focused()

    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_label("表示モード").select_option("dark")
    expect(page.locator("html")).to_have_attribute("data-mode", "dark")
    choices.first.press("Enter")
    expect(page.get_by_role("heading", name=names[0], exact=True, level=1)).to_be_visible()
    expect(page).to_have_url(re.compile(re.escape(paths[0]) + "$"))
    expect(side).to_be_hidden()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    capture(page, "inventory-detail-mobile", "390pxで同じ商品の専用詳細を表示")
    back.press("Enter")
    expect(page).to_have_url(origin)
    expect(search).to_have_value("照合倉庫")
    expect(table.get_by_role("link", name=names[0], exact=True)).to_be_focused()

    browser = page.context.browser
    assert browser is not None
    direct = browser.new_page(viewport={"width": 1440, "height": 844})
    try:
        url = str(api.base_url).rstrip("/")
        direct_reads = []
        direct.on("request", lambda req: direct_reads.append(urlsplit(req.url).path))
        direct.goto(url + "/" + paths[0])
        direct.get_by_role("button", name="提供チーム", exact=True).click(timeout=30000)
        expect(direct.get_by_role("heading", name=names[0], exact=True, level=1)).to_be_visible()
        expect(direct.locator(".paired-list")).to_have_count(0)
        assert "/api/catalog-page" not in direct_reads
    finally:
        direct.close()


@pytest.fixture
def notice_project(portal_session: PortalSession) -> str:
    """管理者が二人の合成利用者を同じ通知確認プロジェクトに所属させる。"""
    api, _, _ = portal_session
    credential = headers(api, "admin")
    project = "notice-read-team"
    api.put(
        f"/api/workspace/units/{project}",
        headers=credential,
        json={"name": "通知確認チーム", "kind": "project"},
    ).raise_for_status()
    for subject in ("consumer", "provider"):
        api.put(
            "/api/workspace/memberships",
            headers=credential,
            json={"subject": subject, "unit_id": project},
        ).raise_for_status()
    return project


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で通知を再送する。"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("狭幅・暗色で通知を再送する。")
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色で通知を再送する。"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("通常幅・暗色で通知を再送する。")
        ),
    ),
)
def test_notification_retry_keeps_audience_and_message(
    portal_session: PortalSession, notice_project: str, width: int, mode: str
) -> None:
    """配信前の失敗時は宛先と入力を残し、再試行すると二人の受信箱に同じ通知を一件だけ記録する。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    recipients = [headers(api, role) for role in ("consumer", "provider")]
    unaffected = headers(api, "auditor")
    body_text = "合成通知です。\n作業は予定の時刻に再開します。"
    draft = {
        "project": notice_project,
        "asset_id": "",
        "title": "再試行の配信結果を確認",
        "body": body_text,
    }
    endpoint = str(api.base_url).rstrip("/") + "/api/notifications"

    def sent(request: Request) -> bool:
        return request.url == endpoint and request.method == "POST"

    def inbox(credential: dict[str, str]) -> dict[str, Any]:
        return api.get("/api/notifications", headers=credential).raise_for_status().json()

    def audit() -> list[dict[str, Any]]:
        return (
            api.get("/api/audit", headers=admin, params={"action": "notify"}).raise_for_status().json()
        )

    baseline = [inbox(credential) for credential in recipients]
    outside_baseline = inbox(unaffected)
    audit_baseline = audit()
    attempts: list[object] = []

    def track(request: Request) -> None:
        if sent(request):
            attempts.append(request.post_data_json)

    page.on("request", track)
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "通知")
    compose = page.get_by_role("link", name="利用者に通知を送る", exact=True)
    recipient = page.get_by_label("送信先", exact=True)
    title = page.get_by_label("件名", exact=True)
    body = page.get_by_label("お知らせ本文", exact=True)

    def fill() -> None:
        compose.click()
        recipient.select_option(notice_project)
        title.fill(draft["title"])
        body.fill(body_text)

    fill()
    page.get_by_role("link", name="キャンセル", exact=True).click()
    expect(page.get_by_role("link", name="受信した通知", exact=True)).to_have_attribute(
        "aria-current", "page"
    )
    expect(compose).to_be_visible()
    expect(body).to_have_count(0)
    assert attempts == [] and audit() == audit_baseline

    fill()
    send = page.get_by_role("button", name="通知を送信", exact=True)
    failure = "現在通知を配信できません。時間をおいて再度お試しください。"

    def fail_before_write(route: Route) -> None:
        if sent(route.request):
            route.fulfill(status=503, json={"detail": failure})
        else:
            route.continue_()

    page.route(endpoint, fail_before_write)
    try:
        with page.expect_response(lambda response: sent(response.request)) as rejected:
            send.press("Enter")
        assert rejected.value.status == 503
        expect(page.locator("#app")).not_to_have_attribute("aria-busy", "true")
        expect(page).to_have_url(re.compile(r"#/notifications/create$"))
        expect(page.get_by_role("alert")).to_have_text(failure)
        expect(page.get_by_role("region", name="通知の送信結果")).to_have_count(0)
        expect(send).to_be_enabled()
        expect(send).to_be_focused()
        expect(recipient).to_have_value(notice_project)
        expect(title, "[notice-retry-keeps-title]").to_have_value(draft["title"])
        expect(body).to_have_value(body_text)
        assert attempts == [draft] and audit() == audit_baseline
        assert [inbox(credential) for credential in recipients] == baseline
        assert inbox(unaffected) == outside_baseline
        capture(page, "notice-send-retry", "配信失敗と、変更されなかった送信先・件名・本文")
    finally:
        page.unroute(endpoint, fail_before_write)

    with page.expect_response(lambda response: sent(response.request)) as delivered:
        send.press("Enter")
    response = delivered.value
    assert response.status == 201
    notice_id = response.json()["id"]
    expect(page.get_by_text("通知を送信しました", exact=True)).to_be_visible()
    receipt = page.get_by_role("region", name="通知の送信結果")
    expect(
        receipt.get_by_text("通知ID " + notice_id, exact=True), "[notice-result-matches-id]"
    ).to_be_visible()
    expect(
        receipt.get_by_text("配信範囲：通知確認チーム", exact=True), "[notice-result-matches-project]"
    ).to_be_visible()
    expect(receipt.get_by_text("商品：", exact=False)).to_have_count(0)
    expect(page).to_have_url(re.compile(r"#/notifications$"))
    row = page.get_by_role("row").filter(has=page.get_by_text(draft["title"], exact=True))
    expect(row).to_have_count(1)
    expect(row).to_contain_text("作業は予定の時刻に再開します。")
    assert attempts == [draft, draft]
    events = audit()
    assert events[1:] == audit_baseline
    assert events[0]["request_id"] == response.headers["x-request-id"]
    assert (events[0]["actor"], events[0]["project"], events[0]["detail"]) == (
        "admin",
        notice_project,
        draft["title"],
    )
    for credential, before in zip(recipients, baseline, strict=True):
        after = inbox(credential)
        assert after["total"] == before["total"] + 1 and after["unread"] == before["unread"] + 1
        assert after["items"][1:] == before["items"]
        saved = after["items"][0]
        assert (saved["id"], saved["sender"], saved["project"], saved["title"], saved["body"]) == (
            notice_id,
            "admin",
            notice_project,
            draft["title"],
            body_text,
        )
        assert saved["unread"] is True
    assert inbox(unaffected) == outside_baseline
    capture(page, "notice-send-result", "再試行して記録した通知の識別子と所属先だけを表示")
    compose.click()
    expect(recipient).to_be_visible()
    page.get_by_role("link", name="キャンセル", exact=True).click()
    expect(compose).to_be_visible()
    expect(receipt).to_have_count(0)
    assert attempts == [draft, draft]


@pytest.mark.parametrize(
    ("width", "mode"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("狭幅・明色で送信結果を確認する。"),
        ),
        pytest.param(
            390,
            "dark",
            id="mobile-dark",
            marks=pytest.mark.case_detail("狭幅・暗色で送信結果を確認する。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("通常幅・明色で送信結果を確認する。"),
        ),
        pytest.param(
            1440,
            "dark",
            id="wide-dark",
            marks=pytest.mark.case_detail("通常幅・暗色で送信結果を確認する。"),
        ),
    ),
)
def test_notification_result_distinguishes_global_and_product(
    portal_session: PortalSession, width: int, mode: str
) -> None:
    """全体と商品付き申請元を別の結果として表示し、提供環境を受信範囲と混同しない。"""
    api, page, capture = portal_session
    owner, consumer = (headers(api, persona) for persona in ("provider", "consumer"))
    asset, _, _ = approved(api, owner, consumer)
    outside_project = headers(api, "auditor")
    browser = page.context.browser
    assert browser is not None
    viewport = {"width": width, "height": 844}
    page.set_viewport_size(viewport)
    provider = browser.new_page(viewport=viewport)
    audience = page.get_by_role("region", name="通知の送信結果")
    try:
        for screen, role, field, target, title, range_label, asset_id in (
            (
                page,
                "管理者",
                "送信先",
                "*",
                "全体への確認通知",
                "全利用者（所属プロジェクトを問わない）",
                "",
            ),
            (
                provider,
                "提供チーム",
                "送信先のAPIと利用プロジェクト",
                f"{asset}/finance/sandbox",
                "申請元への確認通知",
                "名称未登録（finance）",
                asset,
            ),
        ):
            open_portal(api, screen, role)
            screen.get_by_label("表示モード").select_option(mode)
            expect(screen.locator("html")).to_have_attribute("data-mode", mode)
            navigate(screen, "通知")
            result = screen.get_by_role("region", name="通知の送信結果")
            expect(result).to_have_count(0)
            screen.get_by_role("link", name="利用者に通知を送る", exact=True).click()
            recipient = screen.get_by_label(field, exact=True)
            recipient.select_option(target)
            if asset_id:
                expect(recipient.locator("option:checked")).to_have_text(
                    "在庫 · 名称未登録（finance） · 検証"
                )
            body = "合成環境の案内です。"
            screen.get_by_label("件名", exact=True).fill(title)
            screen.get_by_label("お知らせ本文", exact=True).fill(body)
            with screen.expect_response(
                lambda response: (
                    response.request.method == "POST"
                    and urlsplit(response.url).path == "/api/notifications"
                )
            ) as sent:
                screen.get_by_role("button", name="通知を送信", exact=True).click()
            response = sent.value
            notice_id = response.json()["id"]
            project = "finance" if asset_id else "*"
            assert response.status == 201 and response.request.post_data_json == {
                "asset_id": asset_id,
                "project": project,
                "title": title,
                "body": body,
            }
            expect(screen.get_by_text("通知を送信しました", exact=True)).to_be_visible()
            expect(result.get_by_text("通知ID " + notice_id, exact=True)).to_be_visible()
            expect(result.get_by_text("配信範囲：" + range_label, exact=True)).to_be_visible()
            product = result.get_by_text("商品：在庫", exact=True)
            if asset_id:
                expect(product).to_be_visible()
                expect(result.get_by_text("環境で宛先は絞りません。", exact=True)).to_be_visible()
                expect(result.get_by_text("検証", exact=True)).to_have_count(0)
                capture(screen, "notice-result-provider", "申請元のプロジェクトと商品を示した送信結果")
            else:
                expect(product).to_have_count(0)
                capture(
                    screen, "notice-result-global", "全利用者（所属プロジェクトを問わない）への送信結果"
                )
            inbox = api.get("/api/notifications", headers=consumer).raise_for_status().json()
            received = [item for item in inbox["items"] if item["id"] == notice_id]
            assert len(received) == 1
            assert (received[0]["project"], received[0].get("asset_id", ""), received[0]["body"]) == (
                project,
                asset_id,
                body,
            )
            outside_inbox = (
                api.get("/api/notifications", headers=outside_project).raise_for_status().json()
            )
            assert any(item["id"] == notice_id for item in outside_inbox["items"]) == (project == "*")
            assert screen.evaluate("document.documentElement.scrollWidth") == width
        consumer_page = browser.new_page(viewport=viewport)
        try:
            open_portal(api, consumer_page, "利用チーム")
            navigate(consumer_page, "通知")
            expect(consumer_page.get_by_role("region", name="通知の送信結果")).to_have_count(0)
            expect(
                consumer_page.get_by_role("row").filter(has_text="申請元への確認通知")
            ).to_be_visible()
        finally:
            consumer_page.close()
        expect(
            audience.get_by_text("配信範囲：全利用者（所属プロジェクトを問わない）", exact=True)
        ).to_be_visible()
    finally:
        provider.close()
