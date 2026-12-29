"""集計結果をグラフと表で表示する。"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from apis import activity as activity_api
from content.access_log_display import local_time
from content.button_style import button_classes
from content.input_rules import input_rule
from content.portal_labels import DEVICE_TIME
from puepy import t
from routing.portal_navigation import load
from runtime.portal_ui import action, ctx, value

from components.activity_filters import (
    MEASURES,
    bucket_interval,
    filter_form,
    graph,
    inspect_bucket,
)
from components.controls import btn, field


def metrics_view() -> None:
    """フィルター・時系列グラフ・明細表を描画する。"""
    if "workspace" in ctx and "dims" in ctx:
        filter_form(True, ctx["filters"], ctx["dims"], ctx["workspace"])
    data = ctx.get("metrics")
    if data is None:
        t.p("メトリクスを取得できませんでした。")
        btn("メトリクスを再読み込み", load, intent="view")
    else:
        metrics_result(data, ctx["filters"]["measure"])
    monthly_form()


def metrics_result(data: dict[str, Any], key: str) -> None:
    """対象期間の集計とログへの入口を表示する。"""
    pts = data["points"]
    period = (data["start"], data["end"])
    minutes = data["minutes"]
    recorded = [p for p in pts if p["calls"]]
    with t.section(classes="box"):
        t.h2("選択期間の呼び出し結果")
        t.p(
            f"{local_time(period[0])} ～ {local_time(period[1])}（{minutes}分ごとに集計）",
            classes="muted",
        )
        if not recorded:
            t.p(
                "この期間に呼び出しの記録はありません。期間や詳細条件を変更して、もう一度お試しください。"
            )
            return
        calls = sum(p["calls"] for p in recorded)
        errors = sum(p["errors"] for p in recorded)
        denied = sum(p["denied"] for p in recorded)
        maximum = max(p["max_ms"] for p in recorded)
        with t.div(classes="stat-grid"):
            for label, value in (
                ("呼び出し", f"{calls:,} 件"),
                ("エラー（HTTP 400以上）", f"{errors:,} 件"),
                ("エラーのうち拒否（401・403・429）", f"{denied:,} 件"),
                ("最大応答時間", f"{maximum:,} ms"),
            ):
                with t.article(classes="stat"):
                    t.span(label)
                    t.strong(value)
        investigation_link(investigation_peak(recorded, errors), errors, minutes, period)
    with t.section(classes="box"):
        t.h2(MEASURES[key])
        graph(pts, key, minutes, period)
        with t.details():
            t.summary("データを表で確認")
            with t.div(classes="table-scroll"), t.table():
                with t.thead(), t.tr():
                    for title in (f"期間の開始（{DEVICE_TIME}）", MEASURES[key], "記録"):
                        t.th(title)
                with t.tbody():
                    for p in pts:
                        with t.tr():
                            t.td(local_time(p["at"]), title=p["at"])
                            t.td(str(p[key]) if p["calls"] else "呼び出しなし")
                            with t.td():
                                btn(
                                    "ログを見る", inspect_bucket, p["at"], minutes, period, intent="view"
                                )


def investigation_peak(recorded: list[dict[str, Any]], errors: int) -> dict[str, Any]:
    """調査先とグラフ上の強調に同じ時間帯を選ぶ。"""
    focus = "errors" if errors else "max_ms"
    return max(recorded, key=lambda p: (p[focus], p["at"]))


def investigation_link(
    peak: dict[str, Any],
    errors: int,
    minutes: int,
    period: tuple[str, str],
    *,
    project: str = "",
) -> None:
    """選ばれた時間帯の件数・判定理由と同じ範囲のログへの入口を示す。"""
    start, end = bucket_interval(peak["at"], minutes, period)
    t.h3("エラーが最も多い時間帯" if errors else "応答に最も時間がかかった時間帯", data_icon="history")
    detail = f"エラー {peak['errors']:,} 件" if errors else f"最大応答時間 {peak['max_ms']:,} ms"
    if project:
        start_utc, end_utc = (
            datetime.fromisoformat(stamp).astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
            for stamp in (start, end)
        )
        t.p(f"{start_utc} ～ {end_utc} · {detail}")
        t.strong(f"{peak['calls']:,} 件", classes="peak-count")
        t.p("プロジェクト集計から選んだ時間帯です。表示先は本人のログです。", classes="muted")
        btn(
            "この時間帯の本人ログを開く",
            inspect_bucket,
            peak["at"],
            minutes,
            period,
            project,
            intent="view",
        )
    else:
        t.p(f"{local_time(start)} ～ {local_time(end)} · {detail}")
        t.p("閲覧できるログで、呼び出し先と応答結果を確認できます。", classes="muted")
        btn("この時間帯のログを開く", inspect_bucket, peak["at"], minutes, period, intent="view")


async def measure_month() -> None:
    """選択中の部署の月間値を取得する。"""
    ctx["monthly_latency"] = await activity_api.monthly_latency(
        value("metric-month"), value("metric-environment"), ctx["filters"]["unit"]
    )


def monthly_form() -> None:
    """UTCの集計月・環境と集計対象件数を示す。"""
    result = ctx.get("monthly_latency", {})
    selection = ctx.setdefault("monthly_selection", {})
    with t.section(classes="box"):
        t.h2("月間p95応答時間")
        t.p(
            "環境ごとの応答性能を振り返るときは、対象月の呼び出しの95％が何ミリ秒以内に応答したかを確認できます。"
        )
        with t.form(classes="searchbar", on_submit=action(measure_month)):
            with t.label(classes="field"):
                t.span("対象月（UTC）（必須）")
                t.input(
                    type="month",
                    id="metric-month",
                    value=selection.get("month", datetime.now(UTC).strftime("%Y-%m")),
                    on_change=lambda event: selection.update(month=str(event.target.value)),
                    required=input_rule("metric-month"),
                )
            field(
                "提供環境",
                "metric-environment",
                options=[("sandbox", "検証"), ("staging", "準本番"), ("production", "本番")],
                text=selection.get("environment", "production"),
                on_change=lambda event: selection.update(environment=str(event.target.value)),
            )
            t.button("月間p95を集計", type="submit", classes=button_classes("view"))
        if result:
            measured = "該当なし" if result["p95_ms"] is None else f"{result['p95_ms']} ms"
            t.p(f"{result['month']}（UTC）　月間p95 {measured}　対象 {result['calls']}件", role="status")
