"""管理者の本人ログ一覧から、次ページの同じIDで問い合わせを開く。"""

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
from tests.support.catalog_journey import navigate

__all__ = ["portal_session"]


def insert_invocations(db_path: Path, subject: str) -> str:
    """正常20件より古い本人エラー1件と、新しい他人の1件を合成する。"""
    now = datetime.now(UTC).replace(microsecond=123000) - timedelta(minutes=1)
    records = [(f"own-ok-{i:02}", subject, now - timedelta(seconds=i), 200) for i in range(20)]
    failed_at = now - timedelta(minutes=1)
    records.extend((("own-error", subject, failed_at, 422), ("another-person", "other", now, 200)))
    with sqlite3.connect(db_path) as db:
        for key, actor, at, status in records:
            db.execute(
                """INSERT INTO invocation_logs (
                    request_id, at, actor, owner, project, asset_id, environment, key_id,
                    method, operation, status, duration_ms, diagnostics
                ) VALUES (?, ?, ?, 'supply', 'finance', 'sample', 'sandbox', 'key-demo',
                          'GET', '/items', ?, 37, ?)""",
                (
                    key,
                    at.replace(tzinfo=None).isoformat(sep=" "),
                    actor,
                    status,
                    json.dumps(
                        {
                            "started_at": (at - timedelta(milliseconds=37)).isoformat(),
                            "responded_at": at.isoformat(),
                            "reason": "synthetic_error",
                        }
                    ),
                ),
            )
    return failed_at.strftime("%Y-%m-%d %H:%M:%S.123 UTC")


@pytest.mark.parametrize(
    ("width", "mode"),
    tuple(
        pytest.param(width, mode, marks=pytest.mark.case_detail(description))
        for width, mode, description in (
            (390, "light", "狭幅の明色で本人ログを次ページへ送る。"),
            (390, "dark", "狭幅の暗色で本人ログを次ページへ送る。"),
            (1440, "light", "広幅の明色で本人ログを次ページへ送る。"),
            (1440, "dark", "広幅の暗色で本人ログを次ページへ送る。"),
        )
    ),
)
def test_admin_pages_only_personal_logs(
    portal_session: PortalSession, tmp_path: Path, width: int, mode: str
) -> None:
    """管理者でも本人分を20件ずつ表示し、次ページで選んだエラーの情報とIDを引き継ぐ。"""
    api, page, capture = portal_session
    admin = headers(api, "admin")
    profile = api.get("/api/me", headers=admin).raise_for_status().json()
    assert profile["admin"]
    utc = insert_invocations(tmp_path / "portal.db", profile["subject"])
    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "管理者")
    page.get_by_label("表示モード").select_option(mode)
    expect(page.locator("html")).to_have_attribute("data-mode", mode)
    navigate(page, "アクセスログ")
    table = page.get_by_role("table", name="アクセスログ一覧")
    expect(table.locator("tbody tr"), "[personal-log-owner-page-size]").to_have_count(20)
    expect(table.get_by_role("link").first).to_have_text("own-ok-00")
    expect(table.get_by_role("link").last).to_have_text("own-ok-19")
    expect(table).not_to_contain_text("another-person")
    expect(page.get_by_label("期間", exact=True)).to_be_hidden()
    expect(page.get_by_role("button", name="アクセスログをダウンロードして保存")).to_be_visible()
    capture(page, "personal-log-first-page", "管理者にも本人の20件だけを表示するアクセスログ一覧")
    page.get_by_role("button", name="次へ", exact=True).click()
    expect(table.locator("tbody tr")).to_have_count(1)
    link = table.get_by_role("link", name="own-error", exact=True)
    expect(link).to_be_visible()
    link.press("Enter")
    detail = page.get_by_role("table", name="呼び出しの詳細")
    for label, value in (
        ("呼び出し開始", utc.replace(".123 UTC", ".086 UTC")),
        ("応答", utc),
        ("処理時間", "37 ms"),
        ("結果", "クライアントエラー（HTTP 422）"),
        ("エラーコード", "synthetic_error"),
        ("リクエストID", "own-error"),
        ("キーID", "key-demo"),
        ("呼び出し元ID", profile["subject"]),
    ):
        expect(
            detail.get_by_role("row").filter(has=page.get_by_role("rowheader", name=label, exact=True))
        ).to_contain_text(value)
    capture(page, "personal-log-second-page-error", "次ページから開いた本人エラーの時刻・結果・ID")
    page.get_by_role("button", name="このIDで問い合わせる", exact=True).click()
    expect(page.get_by_role("heading", name="この呼び出しについて問い合わせる")).to_be_visible()
    expect(page.locator("p.mono").filter(has_text="own-error")).to_be_visible()
    expect(page.locator("p.mono").filter(has_text="another-person")).to_have_count(0)
    capture(page, "personal-log-inquiry", "次ページで選んだエラーIDを引き継いだ問い合わせ入力")
