"""利用状況の集計と直近ログを表示する。"""

from __future__ import annotations

from typing import Any

from actions.dashboard_projects import (
    ProjectDashboard,
    can_filter_dashboard,
    close_project_dashboard,
    current_project_dashboard,
    select_dashboard_project,
)
from actions.logs import detail_path
from content.access_log_display import local_time
from puepy import t
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, role_title

from components.activity_filters import graph
from components.controls import btn, field
from components.metrics import investigation_link


def recent_calls(logs: list[dict[str, Any]] | None) -> None:
    """取得できた本人の呼び出しを4件まで詳細と結び付ける。"""
    for row in (logs or [])[:4]:
        with t.div(classes="recent-call"):
            t.strong(str(row["status"]))
            operation = row["method"] + " " + (row["operation"] or "操作未確定")
            if request_id := row.get("request_id"):
                t.a(
                    operation + " の詳細",
                    href="#/" + detail_path(request_id),
                    aria_label=f"{operation} の詳細（リクエストID {request_id}）",
                )
            else:
                t.span(operation)
            t.small(local_time(row["at"]), title=row["at"])
    if logs is None:
        t.p("最近の呼び出しを取得できませんでした。")
    elif not logs:
        t.p("直近24時間の呼び出しはありません。", classes="muted")


def project_dashboard(state: ProjectDashboard) -> None:
    """プロジェクト全体の集計と本人の実行を混同せずに示す。"""
    with t.section(classes="box", aria_label="利用プロジェクトの絞り込み"):
        if state.options is None:
            t.p("所属プロジェクトを取得できませんでした。")
            btn("利用状況を再読み込み", load, intent="view")
        elif not state.options:
            t.p("現在選べる所属プロジェクトはありません。")
        else:
            field("利用プロジェクト", "dashboard-project", options=state.options, text=state.project)
            btn("選んだプロジェクトを表示", select_dashboard_project, intent="view")
        btn("通常の利用状況に戻る", close_project_dashboard, intent="view")
    if not state.project:
        return
    name = dict(state.options or ())[state.project]
    start, end = (stamp[:19].replace("T", " ") for stamp in state.period)
    t.p(f"現在の絞り込み：{name}", classes="subtitle")
    t.p(f"直近24時間・1時間ごと（UTC）：{start} から {end} まで（終了時刻を含まない）")
    with t.section(classes="box", aria_label="プロジェクトの利用集計"):
        t.h2("プロジェクトの利用集計")
        if state.metrics is None:
            t.p("メトリクスを取得できませんでした。")
        else:
            points = state.metrics["points"]
            minutes = state.metrics["minutes"]
            recorded = [point for point in points if point["calls"]]
            calls = sum(point["calls"] for point in recorded)
            errors = sum(point["errors"] for point in recorded)
            denied = sum(point["denied"] for point in recorded)
            maximum = f"{max(point['max_ms'] for point in recorded):,} ms" if recorded else "—"
            with t.div(classes="stat-grid"):
                for label, value in (
                    ("直近24時間の呼び出し", str(calls)),
                    ("直近24時間のエラー", str(errors)),
                    ("直近24時間の拒否（401・403・429）", str(denied)),
                    ("直近24時間の最大応答時間", maximum),
                ):
                    with t.article(classes="stat"):
                        t.span(label)
                        t.strong(value)
            if recorded:
                investigation_link(recorded, errors, minutes, state.period, project=state.project)
            else:
                t.p("直近24時間に呼び出しはありません。別の所属プロジェクトを選べます。")
            if points:
                graph(points, "calls", minutes, state.period, project=state.project)
        t.h3("利用申請の審査状況")
        t.p(
            "本人の個人申請と、所属先全員向けの共有申請を集計します。件数は現在の利用可否を示しません。",
            classes="muted",
        )
        if state.requests is None:
            t.p("利用申請を取得できませんでした。")
        else:
            with t.div(classes="stat-grid"):
                for label, status in (("承認待ち", "pending"), ("承認済みの利用申請", "approved")):
                    with t.article(classes="stat"):
                        t.span(label)
                        t.strong(str(sum(row["status"] == status for row in state.requests)))
    with t.section(classes="box", aria_label="選択したプロジェクトの有効な利用権"):
        t.h2("有効な利用権")
        if state.entitlements is None:
            t.p("有効な利用権を取得できませんでした。")
        else:
            with t.div(classes="stat-grid"), t.article(classes="stat"):
                t.span("有効なAPI・環境")
                t.strong(str(state.entitlements["active_count"]))
            products = state.entitlements.get("active_product_count")
            with t.article(classes="stat"):
                t.span("利用できるAPI商品数（版・環境の重複を除く）")
                t.strong(str(products) if type(products) is int and products >= 0 else "未確認")
            checked = state.entitlements["as_of"][:19].replace("T", " ")
            t.p(f"確認時刻：{checked} UTC")
            t.p(
                "本人分と共有分の同じAPIの版・環境は1件です。"
                "認証情報の期限や一時的な呼び出し制限は含みません。",
                classes="muted",
            )
    with t.section(classes="box", aria_label="選択したプロジェクト内の本人の最近の呼び出し"):
        t.h2("このプロジェクトでの自分の最近の呼び出し")
        t.p("実行時刻は端末の時間帯で表示します。", classes="muted")
        recent_calls(state.logs)
    if any(part is None for part in (state.metrics, state.requests, state.logs, state.entitlements)):
        btn("利用状況を再読み込み", load, intent="view")


def dashboard_view() -> None:
    """利用件数とメトリクスを表示する。"""
    summary = ctx.get("dashboard")
    t.p(role_title() + "としての利用状況", classes="subtitle")
    if can_filter_dashboard(ctx["me"]):
        if state := current_project_dashboard():
            project_dashboard(state)
            return
        btn("所属プロジェクトで絞る", select_dashboard_project, intent="view")
    if summary is None:
        t.p("利用状況の件数を取得できませんでした。")
    else:
        with t.div(classes="stat-grid"):
            cards = [
                ("直近24時間の呼び出し", summary["calls"]),
                ("直近24時間のエラー", summary["errors"]),
            ]
            if ctx["me"]["owners"] or ctx["me"]["admin"]:
                cards.append(("管理対象のAPI", summary["inventory"]))
            cards.extend([("承認待ち", summary["pending"]), ("利用中の契約", summary["approved"])])
            for label, count in cards:
                with t.article(classes="stat"):
                    t.span(label)
                    t.strong(str(count))
    with t.div(classes="home-panels"):
        with t.section(classes="box"):
            t.h2("呼び出し件数の推移")
            t.p("直近24時間・1時間ごと", classes="muted")
            data = ctx.get("home_metrics")
            if data is None:
                t.p("メトリクスを取得できませんでした。")
            else:
                graph(data["points"], "calls", data["minutes"])
            btn("メトリクスを開く", go, "metrics", intent="view")
        with t.section(classes="box"):
            t.h2("自分の最近の呼び出し")
            logs = ctx.get("recent_logs")
            recent_calls(logs)
            btn("アクセスログを開く", go, "logs", intent="view")
    if summary is None or data is None or logs is None:
        btn("利用状況を再読み込み", load, intent="view")
