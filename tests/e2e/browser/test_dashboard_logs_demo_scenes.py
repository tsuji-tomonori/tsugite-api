"""選んだ所属の利用状況から、同じ時間帯の失敗ログを調べる場面を照合する。"""

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import expect

from tests.e2e.browser.test_dashboard_project_scope import count_card, prepare_projects
from tests.e2e.browser.test_personal_review_board import tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog_journey import navigate
from tests.support.screenshots import capture_image, capture_scene
from tests.support.ui_scenes import DEFAULT_CAPTURE_CASES

__all__ = ["portal_session"]

VIEWS = (
    pytest.param(
        390,
        "light",
        id="mobile-light",
        marks=pytest.mark.case_detail("幅390pxの明色で利用状況から本人ログを調べる。"),
    ),
    pytest.param(
        390,
        "dark",
        id="mobile-dark",
        marks=pytest.mark.case_detail("幅390pxの暗色で利用状況から本人ログを調べる。"),
    ),
    pytest.param(
        1280,
        "light",
        id="standard-light",
        marks=pytest.mark.case_detail("幅1280pxの明色で利用状況から本人ログを調べる。"),
    ),
    pytest.param(
        1280,
        "dark",
        id="standard-dark",
        marks=pytest.mark.case_detail("幅1280pxの暗色で利用状況から本人ログを調べる。"),
    ),
    pytest.param(
        1440,
        "light",
        id="wide-light",
        marks=pytest.mark.case_detail("幅1440pxの明色で利用状況から本人ログを調べる。"),
    ),
    pytest.param(
        1440,
        "dark",
        id="wide-dark",
        marks=pytest.mark.case_detail("幅1440pxの暗色で利用状況から本人ログを調べる。"),
    ),
)
assert tuple((case.id, *case.values) for case in VIEWS) == DEFAULT_CAPTURE_CASES


@pytest.mark.parametrize(("width", "theme"), VIEWS)
def test_dashboard_follows_selected_failure_to_personal_log(
    portal_session: PortalSession, tmp_path: Path, request: pytest.FixtureRequest, width: int, theme: str
) -> None:
    """エラーを含むUTC時間帯を開き、本人の同じ記録の結果・時刻・処理時間を照合する。"""
    api, page, _ = portal_session
    database = tmp_path / "portal.db"
    _, peak = prepare_projects(api, database)
    end = peak + timedelta(hours=1)
    started = peak + timedelta(minutes=47)
    responded = started + timedelta(milliseconds=1280)
    key = "demo-dispatch-failure"
    code = "upstream_unavailable"
    # 元の合成フィクスチャの本人失敗1行に、502と記録済みの時刻を追加する。
    # 実際の外部接続を呼ばず、実APIと実画面が同じ記録をどう読み出すかを検証する。
    with sqlite3.connect(database) as db:
        changed = db.execute(
            """UPDATE invocation_logs SET
                    request_id = ?, at = ?, status = 502, duration_ms = 1280, diagnostics = ?
                 WHERE request_id = 'dispatch-missing' AND actor = 'consumer' AND project = 'dispatch'""",
            (
                key,
                responded.replace(tzinfo=None).isoformat(sep=" "),
                json.dumps(
                    {
                        "reason": code,
                        "started_at": started.isoformat(),
                        "responded_at": responded.isoformat(),
                    }
                ),
            ),
        )
        assert changed.rowcount == 1

    page.set_viewport_size({"width": width, "height": 844})
    open_portal(api, page, "利用チーム")
    page.get_by_label("表示モード").select_option(theme)
    expect(page.locator("html")).to_have_attribute("data-mode", theme)
    navigate(page, "利用状況")
    page.get_by_role("button", name="所属プロジェクトで絞る", exact=True).press("Enter")
    page.get_by_role("combobox", name="利用プロジェクト", exact=True).select_option("dispatch")
    page.get_by_role("button", name="選んだプロジェクトを表示", exact=True).press("Enter")
    expect(page.get_by_text("現在の絞り込み：B 出荷", exact=True)).to_be_visible()
    expect(count_card(page, "直近24時間の呼び出し")).to_have_text("3")
    expect(count_card(page, "直近24時間のエラー")).to_have_text("1")
    info = page.get_by_role("region", name="プロジェクトの利用集計", exact=True)
    expect(info.get_by_role("heading", name="エラーが最も多い時間帯", exact=True)).to_be_visible()
    interval = " ～ ".join(stamp.strftime("%Y-%m-%d %H:%M:%S UTC") for stamp in (peak, end))
    expect(info.get_by_text(f"{interval} · エラー 1 件", exact=True)).to_be_visible()
    logs = info.get_by_role("button", name="この時間帯の本人ログを開く", exact=True)
    tab_to(page, logs)
    capture_scene(request.node, page, 442, 4, "consumer", logs)
    with page.expect_response(
        lambda response: urlsplit(response.url).path == "/api/access-logs"
    ) as consulted:
        page.keyboard.press("Enter")
    assert consulted.value.ok
    params = parse_qs(urlsplit(consulted.value.url).query)
    assert {name: params[name] for name in ("project", "scope", "start", "end")} == {
        "project": ["dispatch"],
        "scope": ["personal"],
        "start": [peak.isoformat()],
        "end": [end.isoformat()],
    }
    rows = {row["request_id"]: row for row in consulted.value.json()}
    assert set(rows) == {key, "dispatch-ok"} and rows[key]["status"] == 502
    table = page.get_by_role("table", name="アクセスログ一覧")
    error = table.get_by_role("link", name=key, exact=True)
    expect(table.locator("tbody").get_by_role("row")).to_have_count(2)
    row = table.get_by_role("row").filter(has=page.get_by_role("link", name=key, exact=True))
    expect(row.get_by_text("502 サーバーエラー", exact=True)).to_be_visible()
    expect(row.get_by_text("GET /items", exact=True)).to_be_visible()
    tab_to(page, error)
    capture_scene(request.node, page, 442, 9, "consumer", error)
    with page.expect_response(
        lambda response: (
            urlsplit(response.url).path == "/api/access-logs/detail"
            and parse_qs(urlsplit(response.url).query).get("request_id") == [key]
        )
    ) as detail_response:
        page.keyboard.press("Enter")
    assert detail_response.value.ok
    detail = detail_response.value.json()
    assert (detail["request_id"], detail["status"], detail["error_code"], detail["duration_ms"]) == (
        key,
        502,
        code,
        1280,
    )
    assert (
        datetime.fromisoformat(detail["started_at"]) == started
        and datetime.fromisoformat(detail["responded_at"]) == responded
    )
    panel = page.get_by_role("table", name="呼び出しの詳細")

    def fact(label: str, value: str) -> None:
        item = panel.get_by_role("row").filter(has=page.get_by_role("rowheader", name=label, exact=True))
        expect(item.get_by_role("cell")).to_contain_text(value)

    fact("リクエストID", key)
    fact("結果", "サーバーエラー（HTTP 502）")
    fact("呼び出し開始", started.strftime("%Y-%m-%d %H:%M:%S.") + "000 UTC")
    fact("応答", responded.strftime("%Y-%m-%d %H:%M:%S.") + "280 UTC")
    fact("処理時間", "1280 ms")
    fact("エラーコード", code)
    fact("HTTPメソッド", "GET")
    fact("操作パス", "/items")
    capture_scene(request.node, page, 442, 13, "consumer", panel.get_by_text(code, exact=True))
    capture_image(
        request.node,
        f"dashboard-log-demo/{request.node.callspec.id}",
        page,
        "selected-failure-detail",
        "同じ本人の失敗記録で結果・時刻・エラーコードを確認",
    )
