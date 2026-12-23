"""監査の2種類のダウンロード開始と、実行・承認を区別する案内を確認する。"""

import json
from typing import Any

import pytest
from playwright.sync_api import Locator, Page, expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session, publish
from tests.support.catalog import FORM, headers, invocation_headers
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_scene

__all__ = ["portal_session"]


def read_download(page: Page, button: str, filename: str) -> list[dict[str, Any]]:
    """ブラウザーに渡ったファイルの名前と実際の行を読む。"""
    with page.expect_download() as download:
        page.get_by_role("button", name=button, exact=True).click()
    assert download.value.suggested_filename == filename
    lines = download.value.path().read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def notice(page: Page, filename: str, count: int) -> Locator:
    """ダウンロード開始だけを伝える、そのファイルの通知を取得する。"""
    return page.get_by_role("status").filter(
        has_text=f"{filename}（{count} 件）のダウンロードを開始しました。"
    )


@pytest.mark.parametrize(
    ("width", "theme"),
    (
        pytest.param(
            390,
            "light",
            id="mobile-light",
            marks=pytest.mark.case_detail("390px明色の監査ファイル確認。"),
        ),
        pytest.param(
            390, "dark", id="mobile-dark", marks=pytest.mark.case_detail("390px暗色の監査ファイル確認。")
        ),
        pytest.param(
            1280,
            "light",
            id="standard-light",
            marks=pytest.mark.case_detail("1280px明色の監査ファイル確認。"),
        ),
        pytest.param(
            1280,
            "dark",
            id="standard-dark",
            marks=pytest.mark.case_detail("1280px暗色の監査ファイル確認。"),
        ),
        pytest.param(
            1440,
            "light",
            id="wide-light",
            marks=pytest.mark.case_detail("1440px明色の監査ファイル確認。"),
        ),
        pytest.param(
            1440, "dark", id="wide-dark", marks=pytest.mark.case_detail("1440px暗色の監査ファイル確認。")
        ),
    ),
)
def test_audit_export_notice(
    portal_session: PortalSession, width: int, theme: str, request: pytest.FixtureRequest
) -> None:
    """アクセス1件、同じ実行IDの業務操作2件、別IDの承認1件を混ぜず、画面と実ファイルを照合する。"""
    api, page, capture = portal_session
    owner, user = (headers(api, role) for role in ("provider", "consumer"))
    versioned = {**FORM, "spec": {**FORM["spec"], "info": {**FORM["spec"]["info"], "version": "1.0.0"}}}
    url, asset = publish(api, owner, versioned)
    application = (
        api.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "月末の棚卸し"},
        )
        .raise_for_status()
        .json()
    )
    reason = "棚卸しの用途を確認しました"
    approval = (
        api.post(
            "/api/requests/" + application["id"],
            headers=owner,
            json={"action": "approve", "revision": application["revision"], "reason": reason},
        )
        .raise_for_status()
        .headers["x-request-id"]
    )
    path = "/api/invoke/stock-lookup/sandbox/finance/items"
    credentials = invocation_headers(api, user)
    trace, other = [
        api.get(path, headers=credentials).raise_for_status().headers["x-request-id"] for _ in range(2)
    ]
    assert len({approval, trace, other}) == 3

    page.set_viewport_size({"width": width, "height": 900})
    with page.expect_response(lambda response: response.ok and response.url.endswith("/api/me")) as me:
        open_portal(api, page, "監査担当")
    identity = me.value.json()
    assert identity["auditor"] and not identity["admin"]
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "監査履歴")
    search_id = page.get_by_label("照合するリクエストID")
    search_id.fill(trace)
    expect(search_id).to_have_value(trace)
    search = page.get_by_role("button", name="IDで検索", exact=True)
    expect(search).to_be_visible()
    capture_scene(request.node, page, 450, 0, "auditor", search_id)
    search.click()
    table = page.get_by_role("table", name="監査履歴一覧")
    selected = table.get_by_role("row").filter(has_text=trace)
    access = read_download(page, "アクセスログをダウンロードして保存", "access-log.jsonl")
    assert [(r["request_id"], r["asset_id"], r["status"]) for r in access] == [(trace, asset["id"], 200)]
    expect(notice(page, "access-log.jsonl", 1), "[audit-access-download-notice]").to_be_visible()
    expect(notice(page, "audit-log.jsonl", 1)).to_have_count(0)
    capture(page, "audit-access-download-notice", "アクセスログの名前と実際の1件を確認する")

    selected.get_by_role("link", name=trace, exact=True).click()
    detail = page.get_by_role("table", name="呼び出しの詳細")
    expect(detail).to_contain_text(trace)
    version_row = detail.get_by_role("row").filter(has_text="実行時の公開版")
    expect(
        version_row.get_by_role("cell", name="1", exact=True), "[audit-executed-release]"
    ).to_be_visible()
    version = detail.get_by_role("row").filter(has_text="実行時のOpenAPI仕様バージョン")
    expect(version.get_by_role("cell", name="1.0.0", exact=True)).to_be_visible()
    expect(detail.get_by_text("人による承認", exact=True)).to_be_visible()
    capture_scene(request.node, page, 450, 4, "auditor", version)
    expect(page.get_by_text(approval, exact=True)).to_be_visible()
    assert all("approval_request_id" not in row and "spec_release_number" not in row for row in access)
    capture(page, "audit-recorded-fields-only", "実行ID、実行時の公開版、別の承認IDを照合する")
    page.get_by_role("button", name="業務操作履歴で照合", exact=True).press("Enter")
    expect(page.get_by_text(f"照合中のリクエストID：{trace}", exact=False)).to_be_visible()
    history = page.get_by_role("table", name="業務操作履歴一覧")
    for operation in ("invoke.start", "invoke.end"):
        entry = history.get_by_role("row").filter(has=page.get_by_text(operation, exact=True))
        expect(entry).to_have_count(1)
        expect(entry).to_contain_text(trace)
        expect(entry.get_by_text(operation, exact=True)).to_be_in_viewport()
    expect(history).not_to_contain_text(other)
    expect(history).not_to_contain_text(approval)
    # 表自体の輪郭はスクロール領域で切れるため、同じ2行を囲む領域を示す。
    history_region = page.get_by_role("region", name="業務操作履歴一覧", exact=True)
    capture_scene(request.node, page, 450, 8, "auditor", history_region)
    events = read_download(page, "業務監査をダウンロードして保存", "audit-log.jsonl")
    assert len(events) == 2 and {r["request_id"] for r in events} == {trace}
    assert {r["action"] for r in events} == {"invoke.start", "invoke.end"}
    expect(notice(page, "audit-log.jsonl", 2), "[audit-event-download-notice]").to_be_visible()
    both = page.get_by_role("region", name="同じ実行IDのダウンロード結果")
    expect(both.get_by_text("対象リクエストID：" + trace, exact=True)).to_be_visible()
    expect(notice(page, "access-log.jsonl", 1)).to_have_count(1)
    expect(both.get_by_text("端末への保存完了は確認していません。", exact=False)).to_be_visible()
    capture_scene(request.node, page, 450, 25.5, "auditor", both)
    capture(page, "audit-execution-download-notice", "実行IDの開始と応答2件を業務監査として保存開始")

    with page.expect_response(
        lambda response: (
            response.ok
            and response.request.method == "GET"
            and "/api/access-logs?" in response.url
            and f"request_id={trace}" in response.url
            and "scope=audit" in response.url
        )
    ):
        page.get_by_role("button", name="同じIDでアクセスログに戻る", exact=True).press("Enter")
    expect(search_id).to_have_value(trace)
    expect(selected).to_have_count(1)
    expect(selected).to_contain_text("200")
    expect(table).not_to_contain_text(other)
    expect(table).not_to_contain_text(approval)
    download = page.get_by_role("button", name="アクセスログをダウンロードして保存", exact=True)
    capture_scene(request.node, page, 450, 21.5, "auditor", download)
    returned = read_download(page, "アクセスログをダウンロードして保存", "access-log.jsonl")
    assert returned == access
    page.get_by_role("link", name=trace, exact=True).click()
    page.get_by_role("button", name="承認の業務操作履歴を開く", exact=True).click()
    expect(page.get_by_text(f"照合中のリクエストID：{approval}", exact=False)).to_be_visible()
    expect(both).to_have_count(0)
    entry = history.get_by_role("row").filter(has_text=approval)
    expect(entry).to_have_count(1)
    expect(entry.get_by_text("approve", exact=True)).to_be_visible()
    approval_reason = entry.get_by_text(reason, exact=True)
    scroll_left = history_region.evaluate("(region) => region.scrollLeft")
    approval_reason.scroll_into_view_if_needed()
    expect(approval_reason).to_be_in_viewport()
    expect(history).not_to_contain_text(trace)
    expect(history).not_to_contain_text(other)
    capture_scene(request.node, page, 450, 13, "auditor", approval_reason)
    history_region.evaluate("(region, left) => { region.scrollLeft = left }", scroll_left)
    expect(notice(page, "audit-log.jsonl", 2)).to_have_count(0)
    decisions = read_download(page, "業務監査をダウンロードして保存", "audit-log.jsonl")
    assert [(r["request_id"], r["action"], r["detail"]) for r in decisions] == [
        (approval, "approve", reason)
    ]
    approval_record = decisions[0]
    assert tuple(
        approval_record[name]
        for name in ("actor", "target_subject", "asset_id", "project", "environment")
    ) == ("provider", "consumer", asset["id"], "finance", "sandbox")
    confirmation = notice(page, "audit-log.jsonl", 1)
    expect(confirmation).to_be_visible()
    capture(page, "audit-approval-download-notice", "別IDの承認1件を実行側の2件と混ぜない")
    capture_scene(request.node, page, 450, 18, "auditor", confirmation)
    request.node.user_properties.append(
        (
            "finding",
            "別の利用申請承認IDの業務操作だけをブラウザーが受け取り、JSON Lines 1行を照合。"
            "画面はアクセスログと別のaudit-log.jsonlの開始通知で、OSでの保存完了は確認していない。",
        )
    )
