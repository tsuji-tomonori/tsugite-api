"""集計結果をグラフと表で表示する。"""

from __future__ import annotations

from typing import Any

from content.access_log_display import local_time
from content.portal_labels import DEVICE_TIME
from puepy import t
from routing.portal_navigation import load
from runtime.portal_ui import ctx

from components.activity_filters import (
    MEASURES,
    bucket_interval,
    filters_view,
    graph,
    inspect_bucket,
)
from components.controls import btn


def metrics_view() -> None:
    """フィルター・時系列グラフ・明細表を描画する。"""
    if "workspace" in ctx and "dims" in ctx:
        filters_view(True)
    data = ctx.get("metrics")
    if data is None:
        t.p("メトリクスを取得できませんでした。")
        btn("メトリクスを再読み込み", load, intent="view")
        return
    metrics_result(data, ctx["filters"]["measure"])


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
            t.p("この期間に呼び出しの記録はありません。検索条件で期間や対象APIを変更できます。")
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
        focus = "errors" if errors else "max_ms"
        peak = max(recorded, key=lambda p: (p[focus], p["at"]))
        start, end = bucket_interval(peak["at"], minutes, period)
        t.h3("エラーが最も多い時間帯" if errors else "応答に最も時間がかかった時間帯")
        detail = f"エラー {peak['errors']:,} 件" if errors else f"最大応答時間 {maximum:,} ms"
        t.p(f"{local_time(start)} ～ {local_time(end)} · {detail}")
        t.p("閲覧できるログで、呼び出し先と応答結果を確認できます。", classes="muted")
        btn("この時間帯のログを開く", inspect_bucket, peak["at"], minutes, period, intent="view")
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
                            t.td(str(p[key]))
                            with t.td():
                                btn(
                                    "ログを見る", inspect_bucket, p["at"], minutes, period, intent="view"
                                )
