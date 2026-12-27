"""集計条件と時系列グラフを表示する。"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from typing import Any

from actions.dashboard_projects import current_project_dashboard
from content.access_log_display import local_time
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document
from puepy import t
from routing.portal_navigation import go, load
from runtime.portal_ui import INITIAL_STATE, action, ctx, value

from components.controls import field
from components.list_layout import disclosure
from components.period_picker import PERIODS, absolute_period, period_choice

MEASURES = {
    "calls": "呼び出し件数",
    "success": "成功件数",
    "errors": "エラー件数",
    "denied": "拒否件数",
    "avg_ms": "平均応答時間（ms）",
    "max_ms": "最大応答時間（ms）",
}


def selected_interval() -> tuple[str, str]:
    """入力した日付と時刻をAPIに渡すUTC日時にまとめる。"""

    def timestamp(key: str) -> str:
        day = value(f"f-{key}-date")
        clock = value(f"f-{key}-time")
        return datetime.fromisoformat(f"{day}T{clock}").isoformat() + "Z"

    return timestamp("start"), timestamp("end")


def submit_filters(chart: bool, event: Any) -> None:
    """日時の前後関係と最大期間を確かめ、入力を保ったまま修正できるようにする。"""
    if value("f-hours") == "custom":
        start, end = selected_interval()
        span = datetime.fromisoformat(end) - datetime.fromisoformat(start)
        if not timedelta(0) < span <= timedelta(days=31):
            event.preventDefault()
            control = document.getElementById("f-end-time")
            control.setCustomValidity("終了日時は開始日時より後で、31日以内にしてください。")
            control.reportValidity()
            control.setCustomValidity("")
            return
    action(apply_filters, chart)(event)


async def apply_filters(chart: bool) -> None:
    """入力条件を適用して再読み込みする。"""
    previous = ctx["filters"]
    f = {k: value("f-" + k) for k in previous if k not in ("start", "end")}
    if f["hours"] == "custom":
        f["hours"] = previous["hours"]
        f["start"], f["end"] = selected_interval()
    else:
        f.update(start="", end="")
    if not chart:
        ctx["access_id"] = value("access-id")
    ctx["filters"] = f
    ctx["log_offset"] = 0
    await load()


def filters_view(chart: bool, *, scope: str = "metrics") -> None:
    """現在の絞り込み条件を表示する。"""
    f = ctx["filters"]
    keys = f if chart else [k for k in f if k not in ("minutes", "measure")]
    count = sum(f[k] != INITIAL_STATE["filters"][k] for k in keys)
    request_id = "" if chart else ctx.get("access_id", "")
    period = "日時指定" if f["start"] or f["end"] else PERIODS[f["hours"]]
    status = "・".join(filter(None, (period, "絞り込み中" if count or request_id else "")))
    if chart:
        names = {item["asset_id"]: item["name"] for item in ctx.get("dims", [])}
        units = {item["id"]: item["name"] for item in ctx.get("workspace", {}).get("units", [])}
        scope_labels = [
            units.get(f["unit"], f["unit"]),
            names.get(f["asset"], f["asset"]),
            f["project"],
            {"production": "本番", "staging": "準本番", "sandbox": "検証"}.get(f["env"], f["env"]),
            "HTTP " + f["status"] if f["status"] else "",
        ]
        status = "・".join([period, *filter(None, scope_labels)])
    if scope == "audit":
        with t.form(
            classes="searchbar audit-id-search", on_submit=lambda event: submit_filters(False, event)
        ):
            field("照合するリクエストID", "access-id", text=request_id)
            with t.button(type="submit", classes=button_classes("view"), aria_label="IDで検索"):
                t.span("IDで検索", classes="search-label")
                t.span("検索", classes="search-short")
    with disclosure("検索条件", status=status, resume=not chart):
        if scope == "audit":
            t.p(
                "担当する部署・プロジェクトの呼び出しを確認できます。管理者と監査担当は全体を確認できます。"
            )
        filter_form(
            chart, f, ctx.get("dims", []), ctx.get("workspace", {}), scope=scope, request_id=request_id
        )


def filter_form(
    chart: bool,
    f: dict[str, str],
    dims: list[dict[str, Any]],
    workspace: dict[str, Any],
    *,
    scope: str = "metrics",
    request_id: str = "",
) -> None:
    """集計範囲を入力するフォームを描画する。"""

    def choice(k: str, title: str, opts: Sequence[tuple[str, str]]) -> None:
        field(title, "f-" + k, options=opts, text=f[k], rule="activity-filter")

    with t.form(on_submit=lambda event: submit_filters(chart, event)):
        with t.div(classes="filter-grid"):
            if not chart and scope != "audit":
                field(
                    "照合するリクエストID",
                    "access-id",
                    text=request_id,
                )
            choices = [
                (u["id"], u["name"])
                for u in workspace.get("units", [])
                if u["id"] in workspace.get("leads", [])
                or (
                    scope == "audit"
                    and ctx["me"].get("auditor")
                    and u["kind"] in ("department", "project")
                )
            ]
            if choices and scope != "personal":
                choice("unit", "集計する部署・プロジェクト", [("", "閲覧できる全範囲")] + choices)
            else:
                t.input(type="hidden", id="f-unit", value="", required=input_rule("f-unit"))
            period_choice(f)
            choice(
                "asset", "対象API", [("", "すべて")] + sorted({(v["asset_id"], v["name"]) for v in dims})
            )
            choice(
                "project",
                "利用プロジェクト",
                [("", "すべて")] + sorted({(v["project"], v["project"]) for v in dims if v["project"]}),
            )
            choice(
                "env",
                "対象環境",
                [("", "すべて"), ("sandbox", "検証"), ("staging", "準本番"), ("production", "本番")],
            )
            choice(
                "status",
                "HTTPステータス",
                [
                    ("", "すべて"),
                    *sorted(
                        {(str(code.value), f"{code.value} {code.phrase}") for code in HTTPStatus}
                        | {
                            (str(row["status"]), str(row["status"]))
                            for row in ctx.get("log_rows", [])
                            if row["status"] not in HTTPStatus._value2member_map_
                        }
                    ),
                ],
            )
            if chart:
                choice("minutes", "集計間隔", [(str(n), str(n) + "分") for n in (1, 5, 15, 60, 1440)])
                choice("measure", "表示指標", list(MEASURES.items()))
            else:
                t.input(
                    type="hidden", id="f-minutes", value=f["minutes"], required=input_rule("f-minutes")
                )
                t.input(
                    type="hidden", id="f-measure", value=f["measure"], required=input_rule("f-measure")
                )
        absolute_period(f)
        t.button("条件を適用", type="submit", classes=button_classes("view"))


def bucket_interval(at: str, minutes: int, period: tuple[str, str] | None) -> tuple[str, str]:
    """集計枠と検索期間が重なる部分の開始・終了日時を返す。"""
    begin = datetime.fromisoformat(at)
    end = begin + timedelta(minutes=minutes)
    if period:
        begin = max(begin, datetime.fromisoformat(period[0]))
        end = min(end, datetime.fromisoformat(period[1]))
    return begin.isoformat(), end.isoformat()


async def inspect_bucket(
    at: str, minutes: int, period: tuple[str, str] | None = None, project: str = ""
) -> None:
    """選択した時間帯のログを開く。"""
    if project:
        state = current_project_dashboard()
        if state is None or state.project != project or state.period != period:
            return
        ctx["filters"].update(project=project, unit="", asset="", env="", status="")
    start, end = bucket_interval(at, minutes, period)
    ctx["filters"].update(start=start, end=end)
    ctx["access_id"] = ""
    ctx["log_offset"] = 0
    me = ctx["me"]
    await go("audit-logs" if me.get("leads") or me["admin"] or me.get("auditor") else "logs")


def graph(
    pts: list[dict[str, Any]],
    key: str,
    minutes: int,
    period: tuple[str, str] | None = None,
    *,
    project: str = "",
    highlight: dict[str, Any] | None = None,
) -> None:
    """時間帯別の集計値を棒グラフで描画する。"""

    def bucket_time(at: str) -> str:
        if project:
            return datetime.fromisoformat(at).astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
        return local_time(at)

    maximum = max([1] + [p[key] for p in pts])
    peak = highlight or max(
        (p for p in pts if p["calls"]), key=lambda p: (p[key], p["at"]), default=None
    )
    t.small("最大目盛 " + str(maximum))
    if any(not point["calls"] for point in pts):
        note = "「—」は呼び出しがなかった時間帯です。"
        if key != "calls":
            note += "「0」は呼び出しがあり、選んだ指標が0の時間帯です。"
        t.p(note, classes="muted")
    with t.div(
        classes="chart-scroll", role="region", aria_label="時間帯別の" + MEASURES[key], tabindex="0"
    ):
        with t.div(classes="chart-series", style=f"--buckets:{len(pts)}"):
            with t.div(classes="time-chart"):
                for p in pts:
                    detail = f"{MEASURES[key]} {p[key]}" if p["calls"] else "呼び出しなし"
                    label = bucket_time(p["at"]) + " · " + detail
                    mark = "—" if not p["calls"] else "0" if p[key] == 0 else ""
                    t.button(
                        mark,
                        type="button",
                        title=label,
                        aria_label=label,
                        classes="time-bar",
                        data_peak="true" if p is peak else "false",
                        data_tooltip=(
                            bucket_time(p["at"])[11:16]
                            + "　"
                            + (f"{p['calls']:,}件" if p["calls"] else "—")
                            if project
                            else None
                        ),
                        style=f"--height:{100 * p[key] / maximum:.2f}%",
                        on_click=action(inspect_bucket, p["at"], minutes, period, project),
                    )
            with t.div(classes="chart-axis"):
                for p in (pts[0], pts[len(pts) // 2], pts[-1]):
                    t.span(bucket_time(p["at"]), title=p["at"])
