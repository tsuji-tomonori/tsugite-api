"""選んだ所属の利用状況から、同じ時間帯の失敗ログを調べる場面を照合する。"""

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.sync_api import Locator, Page, Request, expect

from tests.e2e.browser.test_dashboard_project_scope import count_card, prepare_projects
from tests.e2e.browser.test_personal_review_board import tab_to
from tests.e2e.browser.test_requirement_flows import PortalSession, open_portal, portal_session
from tests.support.catalog import headers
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

    consumer = headers(api, "consumer")
    endpoint = "/api/inquiries"
    assert api.get(endpoint, headers=consumer).raise_for_status().json() == []
    receipt, question = confirm_log_inquiry(page, request, key, width)
    records = api.get(endpoint, headers=consumer).raise_for_status().json()
    assert [(record["inquiry_id"], record["question"]) for record in records] == [(receipt, question)]


def confirm_log_inquiry(
    page: Page, request: pytest.FixtureRequest, key: str, width: int
) -> tuple[str, str]:
    """同じ本人ログが取消の前後と受付表示に残り、確定だけが一度送信される。"""
    sends: list[Request] = []

    def observe(out: Request) -> None:
        if out.method == "POST" and urlsplit(out.url).path == "/api/inquiries":
            sends.append(out)

    page.on("request", observe)
    entry = page.get_by_role("button", name="このIDで問い合わせる", exact=True)
    back = page.get_by_role("link", name="アクセスログの詳細へ戻る", exact=True)
    note = page.get_by_label("問い合わせ内容")
    submit = page.get_by_role("button", name="問い合わせを送信", exact=True)
    summary = page.get_by_role("region", name="問い合わせ対象の呼び出し", exact=True)
    draft = "この呼び出しの結果を確認してください"

    def field(label: str) -> Locator:
        return (
            summary.get_by_role("row")
            .filter(has=page.get_by_role("rowheader", name=label, exact=True))
            .get_by_role("cell")
        )

    entry.press("Enter")
    expect(note).to_be_visible()
    expect(
        summary, "[log-inquiry-summary-retained] 問い合わせる本人ログは入力中も表示する"
    ).to_be_visible()
    expect(field("リクエストID")).to_have_text(key)
    note.fill(draft)
    back.press("Enter")
    expect(page.get_by_role("table", name="呼び出しの詳細")).to_contain_text(key)
    expect(summary).to_have_count(0)
    assert sends == [], "[log-inquiry-cancel-send] 詳細に戻っても問い合わせを送信しない"

    entry.press("Enter")
    expect(field("リクエストID")).to_have_text(key)
    expect(field("結果")).to_have_text("サーバーエラー（HTTP 502）")
    expect(field("処理時間")).to_have_text("1280 ms")
    expect(summary.get_by_role("rowheader")).to_have_text(
        ["商品", "リクエストID", "結果", "操作", "所属（利用プロジェクト）", "環境", "応答", "処理時間"]
    )
    expect(field("商品")).to_have_text("出荷照会")
    expect(field("操作")).to_have_text("GET /items")
    expect(field("所属（利用プロジェクト）")).to_have_text("B 出荷")
    expect(field("環境")).to_have_text("検証")
    expect(page.get_by_text("送信先：運営", exact=True)).to_be_visible()
    expect(page.get_by_text("このリクエストIDを添えて送信します。", exact=True)).to_be_visible()
    expect(summary).not_to_contain_text("dispatch-ok")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    summary_box, form_box = summary.bounding_box(), page.locator("form.chat-inquiry").bounding_box()
    assert summary_box and form_box
    if width == 390:
        assert summary_box["y"] + summary_box["height"] <= form_box["y"]
    else:
        assert summary_box["x"] + summary_box["width"] <= form_box["x"]
    note.fill(draft)
    mode = f"dashboard-log-demo/{request.node.callspec.id}"
    capture_image(request.node, mode, page, "log-inquiry-context", "本人の対象ログと送信前の問い合わせ")

    with page.expect_response(
        lambda result: result.request.method == "POST" and urlsplit(result.url).path == "/api/inquiries"
    ) as accepted:
        submit.press("Enter")
    assert accepted.value.status == 201
    receipt = accepted.value.json()["inquiry_id"]
    assert receipt and receipt != key
    question = f"リクエストID　{key}\n{draft}"
    assert accepted.value.request.post_data_json["question"] == question
    assert accepted.value.json()["question"] == question
    result = page.get_by_text("受付番号 " + receipt, exact=True)
    expect(result).to_have_attribute("role", "status")
    expect(result).to_be_visible()
    expect(field("リクエストID")).to_have_text(key)
    expect(field("結果")).to_have_text("サーバーエラー（HTTP 502）")
    capture_image(request.node, mode, page, "log-inquiry-receipt", "同じ本人ログと確定した受付番号")

    page.get_by_role("link", name="自分の問い合わせ", exact=True).press("Enter")
    rows = page.get_by_role("row").filter(has_text=receipt)
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text(key)
    expect(rows).to_contain_text(draft)
    assert len(sends) == 1, "[log-inquiry-confirm-send] 確定した問い合わせだけを一件送信する"
    return receipt, question
