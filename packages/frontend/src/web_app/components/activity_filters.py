"""集計条件と時系列グラフを表示する。"""

from __future__ import annotations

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
from runtime.portal_ui import action, ctx, value

from components.controls import field
from components.period_picker import absolute_period, period_choice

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


def _filter_options(
    f: dict[str, str], dims: list[dict[str, Any]], workspace: dict[str, Any], scope: str
) -> dict[str, dict[str, str]]:
    """選べる項目と、適用後も確認・解除できるよう残す項目を集める。"""
    units = {
        u["id"]: u["name"]
        for u in workspace.get("units", [])
        if scope != "personal"
        and (
            u["id"] in workspace.get("leads", [])
            or (scope == "audit" and ctx["me"].get("auditor") and u["kind"] in ("department", "project"))
        )
    }
    assets = {item["asset_id"]: item["name"] for item in dims}
    projects = {item["project"]: item["project"] for item in dims if item["project"]}
    statuses = {str(code.value): f"{code.value} {code.phrase}" for code in HTTPStatus}
    for row in ctx.get("log_rows", []):
        status = str(row["status"])
        statuses.setdefault(status, status)
    for key, options in (("asset", assets), ("project", projects), ("status", statuses)):
        if f[key]:
            options.setdefault(f[key], f[key])
    return {
        "unit": units,
        "asset": dict(sorted(assets.items(), key=lambda item: item[1])),
        "project": dict(sorted(projects.items())),
        "env": {"sandbox": "検証", "staging": "準本番", "production": "本番"},
        "status": dict(sorted(statuses.items())),
    }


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

    options_by_field = _filter_options(f, dims, workspace, scope)

    def show(event: Any) -> None:
        if not ctx["busy"]:
            event.currentTarget.form.querySelector("dialog").showModal()

    def cancel(event: Any) -> None:
        event.preventDefault()
        dialog = event.currentTarget.closest("dialog")
        for control in dialog.querySelectorAll("select"):
            control.value = f[str(control.id).removeprefix("f-")]
        dialog.close()

    def clear(event: Any) -> None:
        for control in event.currentTarget.closest("dialog").querySelectorAll("select"):
            control.value = ""

    def apply(event: Any) -> None:
        event.currentTarget.closest("dialog").close()
        event.currentTarget.form.requestSubmit()

    with t.form(
        classes="activity-search" + (" metric-search" if chart else ""),
        on_submit=lambda event: submit_filters(chart, event),
    ):
        if not chart:
            field("照合するリクエストID", "access-id", text=request_id)
        period_choice(f)
        if chart:
            field(
                "集計間隔",
                "f-minutes",
                text=f["minutes"],
                options=[(str(n), str(n) + "分") for n in (1, 5, 15, 60, 1440)],
            )
            field(
                "表示指標",
                "f-measure",
                text=f["measure"],
                options=list(MEASURES.items()),
            )
        else:
            t.input(type="hidden", id="f-minutes", value=f["minutes"], required=input_rule("f-minutes"))
            t.input(type="hidden", id="f-measure", value=f["measure"], required=input_rule("f-measure"))
        absolute_period(f)
        t.button(
            "詳細条件",
            type="button",
            aria_haspopup="dialog",
            classes=button_classes("view"),
            on_click=show,
        )
        t.button(
            "IDで検索" if scope == "audit" else "条件を適用",
            type="submit",
            classes=button_classes("view"),
        )
        with t.dialog(classes="activity-dialog", aria_labelledby="filter-heading", on_cancel=cancel):
            t.h2("詳細条件", id="filter-heading")
            with t.div(classes="condition-fields"):
                if scope == "audit":
                    t.p(
                        "担当する部署・プロジェクトの呼び出しを確認できます。管理者と監査担当は全体を確認できます。"
                    )
                with t.div(classes="filter-grid"):
                    if units := options_by_field["unit"]:
                        field(
                            "集計する部署・プロジェクト",
                            "f-unit",
                            text=f["unit"],
                            options=[("", "閲覧できる全範囲"), *units.items()],
                        )
                    else:
                        t.input(type="hidden", id="f-unit", value="", required=input_rule("f-unit"))
                    for key, label in (
                        ("asset", "対象API"),
                        ("project", "利用プロジェクト"),
                        ("env", "対象環境"),
                        ("status", "HTTPステータス"),
                    ):
                        options = options_by_field[key]
                        if options:
                            field(
                                label,
                                "f-" + key,
                                text=f[key],
                                rule="activity-filter",
                                options=[("", "すべて"), *options.items()],
                            )
                        else:
                            t.input(
                                type="hidden",
                                id="f-" + key,
                                value="",
                                required=input_rule("activity-filter"),
                            )
            with t.div(classes="btn-grouping"):
                t.button(
                    "詳細条件をクリア", type="button", classes=button_classes("view"), on_click=clear
                )
                t.button("キャンセル", type="button", classes=button_classes("view"), on_click=cancel)
                t.button("条件を適用", type="button", classes=button_classes("execute"), on_click=apply)

    selected = [
        "HTTP " + f[key] if key == "status" else options[f[key]]
        for key, options in options_by_field.items()
        if f[key] in options
    ]
    if selected:
        t.p("絞り込み中　" + "、".join(selected), classes="active-filters")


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
