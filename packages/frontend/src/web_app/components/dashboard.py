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
from content.button_style import button_classes
from js import document
from puepy import t
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, role_title

from components.activity_filters import graph
from components.controls import btn, field
from components.metrics import investigation_link, investigation_peak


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


def dashboard_sections() -> None:
    """選択中の所属や期間を変えずに、同じ画面の各集計へ移る。"""
    sections = (
        ("usage-day", "直近24時間"),
        ("usage-chart", "メトリクス"),
        ("usage-recent", "最近の呼び出し"),
    )

    def jump(event: Any) -> None:
        destination = str(event.target.value)
        for key, _label in sections:
            document.getElementById(key + "-button").ariaPressed = str(key == destination).lower()
        target = document.getElementById(destination)
        target.focus()
        target.scrollIntoView()

    with t.nav(classes="work-tabs dashboard-sections", aria_label="利用状況の表示"):
        for key, label in sections:
            t.button(
                label,
                id=key + "-button",
                value=key,
                type="button",
                classes=button_classes("view"),
                aria_pressed=str(key == "usage-day").lower(),
                on_click=jump,
            )


def stat(label: str, count: int | str) -> None:
    """数値に集計対象を添える。"""
    with t.article(classes="stat"):
        t.span(label)
        t.strong(str(count))


def project_dashboard(state: ProjectDashboard) -> None:
    """プロジェクト全体の集計と本人の実行を混同せずに示す。"""
    with t.section(classes="dashboard-picker", aria_label="利用プロジェクトの絞り込み"):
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
    dashboard_sections()
    with t.section(
        classes="dashboard-summary", aria_label="プロジェクトの利用集計", id="usage-day", tabindex="-1"
    ):
        with t.div(classes="dashboard-period"):
            t.h2(f"現在の絞り込み：{name}")
            t.small(f"直近24時間・1時間ごと（UTC）：{start} から {end} まで（終了時刻を含まない）")
        points = state.metrics["points"] if state.metrics is not None else []
        recorded = [point for point in points if point["calls"]]
        errors = sum(point["errors"] for point in recorded)
        with t.div(classes="stat-grid dashboard-key-figures"):
            if state.metrics is not None:
                stat("直近24時間の呼び出し", sum(point["calls"] for point in recorded))
                stat("直近24時間のエラー", errors)
            if state.requests is not None:
                stat("承認待ち", sum(row["status"] == "pending" for row in state.requests))
            if state.entitlements is not None:
                with t.article(classes="stat"):
                    t.span("有効なAPI・環境")
                    t.strong(str(state.entitlements["active_count"]))
        with t.div(classes="dashboard-panels", id="usage-chart", tabindex="-1"):
            if state.metrics is None:
                t.p("メトリクスを取得できませんでした。")
            else:
                minutes = state.metrics["minutes"]
                peak = investigation_peak(recorded, errors) if recorded else None
                with t.section(classes="work-panel dashboard-plot"):
                    t.h2("呼び出しの推移　/　UTC", data_icon="chart")
                    if points:
                        graph(
                            points, "calls", minutes, state.period, project=state.project, highlight=peak
                        )
                with t.section(classes="work-panel dashboard-peak"):
                    if peak:
                        investigation_link(peak, errors, minutes, state.period, project=state.project)
                    else:
                        t.h3("時間帯の詳細", data_icon="history")
                        t.p("直近24時間に呼び出しはありません。別の所属プロジェクトを選べます。")
        if state.metrics is not None:
            maximum = f"{max(point['max_ms'] for point in recorded):,} ms" if recorded else "—"
            with t.div(classes="stat-grid dashboard-secondary"):
                stat("直近24時間の拒否（401・403・429）", sum(point["denied"] for point in recorded))
                stat("直近24時間の最大応答時間", maximum)
        t.h3("利用申請の審査状況")
        t.p(
            "本人の個人申請と、所属先全員向けの共有申請を集計します。件数は現在の利用可否を示しません。",
            classes="muted",
        )
        if state.requests is None:
            t.p("利用申請を取得できませんでした。")
        else:
            stat("承認済みの利用申請", sum(row["status"] == "approved" for row in state.requests))
    with t.section(classes="box", aria_label="選択したプロジェクトの有効な利用権"):
        t.h2("有効な利用権")
        if state.entitlements is None:
            t.p("有効な利用権を取得できませんでした。")
        else:
            products = state.entitlements.get("active_product_count")
            stat(
                "利用できるAPI商品数（版・環境の重複を除く）",
                products if type(products) is int and products >= 0 else "未確認",
            )
            checked = state.entitlements["as_of"][:19].replace("T", " ")
            t.p(f"確認時刻：{checked} UTC")
            t.p(
                "本人分と共有分の同じAPIの版・環境は1件です。"
                "認証情報の期限や一時的な呼び出し制限は含みません。",
                classes="muted",
            )
    with t.section(
        classes="box",
        aria_label="選択したプロジェクト内の本人の最近の呼び出し",
        id="usage-recent",
        tabindex="-1",
    ):
        t.h2("このプロジェクトでの自分の最近の呼び出し")
        t.p("実行時刻は端末の時間帯で表示します。", classes="muted")
        recent_calls(state.logs)
    if any(part is None for part in (state.metrics, state.requests, state.logs, state.entitlements)):
        btn("利用状況を再読み込み", load, intent="view")


def dashboard_view() -> None:
    """利用件数とメトリクスを表示する。"""
    summary = ctx.get("dashboard")
    can_filter = can_filter_dashboard(ctx["me"])
    if can_filter and (state := current_project_dashboard()):
        project_dashboard(state)
        return
    with t.div(classes="dashboard-picker"):
        t.p(role_title() + "としての利用状況", classes="subtitle")
        if can_filter:
            btn("所属プロジェクトで絞る", select_dashboard_project, intent="view")
    dashboard_sections()
    if summary is None:
        t.p("利用状況の件数を取得できませんでした。", id="usage-day", tabindex="-1")
    else:
        with t.div(classes="stat-grid dashboard-key-figures", id="usage-day", tabindex="-1"):
            stat("直近24時間の呼び出し", summary["calls"])
            stat("直近24時間のエラー", summary["errors"])
            stat("承認待ち", summary["pending"])
            stat("利用中の契約", summary["approved"])
    with t.div(classes="home-panels"):
        with t.section(classes="box work-panel", id="usage-chart", tabindex="-1"):
            t.h2("呼び出し件数の推移", data_icon="chart")
            t.p("直近24時間・1時間ごと", classes="muted")
            data = ctx.get("home_metrics")
            if data is None:
                t.p("メトリクスを取得できませんでした。")
            else:
                graph(data["points"], "calls", data["minutes"])
            btn("メトリクスを開く", go, "metrics", intent="view")
        with t.section(classes="box work-panel", id="usage-recent", tabindex="-1"):
            t.h2("自分の最近の呼び出し", data_icon="history")
            logs = ctx.get("recent_logs")
            recent_calls(logs)
            btn("アクセスログを開く", go, "logs", intent="view")
    if summary is not None and (ctx["me"]["owners"] or ctx["me"]["admin"]):
        with t.div(classes="dashboard-secondary"):
            stat("管理対象のAPI", summary["inventory"])
    if summary is None or data is None or logs is None:
        btn("利用状況を再読み込み", load, intent="view")
