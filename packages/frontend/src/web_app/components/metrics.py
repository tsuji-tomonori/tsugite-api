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
    filters_view,
    graph,
    inspect_bucket,
)
from components.controls import btn, field


def metrics_view() -> None:
    """フィルター・時系列グラフ・明細表を描画する。"""
    if "workspace" in ctx and "dims" in ctx:
        filters_view(True)
    monthly_form()
    data = ctx.get("metrics")
    if data is None:
        t.p("メトリクスを取得できませんでした。")
        btn("メトリクスを再読み込み", load, intent="view")
        return
    metrics_result(data, ctx["filters"]["measure"])


def metrics_result(data: dict[str, Any], key: str) -> None:
    """対象期間の集計とログへの入口を表示する。"""
    pts = data["points"]
    with t.section(classes="box"):
        t.h2(MEASURES[key])
        t.p(
            local_time(data["start"]) + " ～ " + local_time(data["end"]),
            classes="muted",
        )
        if not any(p["calls"] for p in pts):
            t.p("この期間に呼び出しの記録はありません。")
        else:
            graph(pts, key, data["minutes"])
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
                            t.td(str(p[key]))
                            with t.td():
                                btn(
                                    "ログを見る", inspect_bucket, p["at"], data["minutes"], intent="view"
                                )


async def measure_month() -> None:
    """選択中の部署の月間値を取得する。"""
    ctx["monthly_latency"] = await activity_api.monthly_latency(
        value("metric-month"), value("metric-environment"), ctx["filters"]["unit"]
    )


def monthly_form() -> None:
    """UTCの集計月・環境と集計対象件数を示す。"""
    result = ctx.get("monthly_latency", {})
    with t.section(classes="box"):
        t.h2("月間p95応答時間")
        with t.form(classes="searchbar", on_submit=action(measure_month)):
            with t.label(classes="field"):
                t.span("対象月（UTC）（必須）")
                t.input(
                    type="month",
                    id="metric-month",
                    value=result.get("month", datetime.now(UTC).strftime("%Y-%m")),
                    required=input_rule("period-date"),
                )
            field(
                "提供環境",
                "metric-environment",
                options=[("sandbox", "検証"), ("staging", "準本番"), ("production", "本番")],
                text=result.get("environment", "production"),
                rule="environment",
            )
            t.button("月間p95を集計", type="submit", classes=button_classes("view"))
        if result:
            measured = "該当なし" if result["p95_ms"] is None else f"{result['p95_ms']} ms"
            t.p(f"{result['month']}（UTC）　月間p95 {measured}　対象 {result['calls']}件", role="status")
