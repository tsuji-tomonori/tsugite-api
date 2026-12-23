"""担当部署の階層・直下の所属と同じ範囲のUTC実績を描画する。"""

from __future__ import annotations

from typing import Any

from actions.department_trend import Trend
from puepy import t

from components.controls import link
from components.workspace_views import ancestors


def scope_hierarchy(
    root: dict[str, Any],
    by_id: dict[str, dict[str, Any]],
    leads: list[str],
    members: list[dict[str, Any]] | None,
    subject: str | None,
) -> None:
    """対象と配下の組織に限り、部署ごとの直接所属と本人の役割を示す。"""
    allowed = set(leads)
    root_id = root["id"]
    branches: dict[str, list[dict[str, Any]]] = {}
    for unit in by_id.values():
        if unit["id"] in allowed and root_id in {n["id"] for n in ancestors(unit, by_id)}:
            branches.setdefault(unit["parent"], []).append(unit)

    def row(unit: dict[str, Any], depth: int) -> None:
        key = unit["id"]
        direct = (
            {item["subject"]: item for item in members if item["unit_id"] == key}
            if members is not None
            else {}
        )
        kind = "部署" if unit["kind"] == "department" else "プロジェクト"
        with t.li(data_unit=key, style=f"--scope-depth:{min(depth, 4)}"):
            t.strong(unit["name"])
            t.small(kind, classes="muted")
            if unit["kind"] == "department":
                t.small("直接所属：未確認" if members is None else f"直接所属：{len(direct)} 人")
            if subject is not None and (mine := direct.get(subject)) and mine.get("leader"):
                name = mine.get("full_name") or mine.get("username")
                role = f"{kind}リーダー（本人）"
                t.small(f"{role}：{name}" if name else role)

    stack = [(root, 0)]
    seen: set[str] = set()

    with t.section(classes="box", aria_label="担当範囲"):
        t.h3("担当範囲")
        t.p("直接所属は、配下を含めない人数です。", classes="muted")
        with t.ol(classes="department-scope-tree"):
            while stack:
                unit, depth = stack.pop()
                key = unit["id"]
                if key in seen:
                    continue
                seen.add(key)
                row(unit, depth)
                children = sorted(
                    branches.get(key, []), key=lambda x: (x["name"], x["id"]), reverse=True
                )
                stack.extend((child, depth + 1) for child in children)
        link("承認依頼を見る", "tasks?scope=actionable", button=True)


def trend_chart(trend: Trend | None) -> None:
    """UTC時間枠の呼び出し件数を、読み込み失敗や無記録と区別して示す。"""
    with t.section(classes="box", aria_label="呼び出しの推移（UTC）"):
        t.h3("呼び出しの推移（UTC）")
        if trend is None:
            t.p("時間帯別の利用実績を取得できませんでした。")
            return
        start, end, points = trend
        t.p(f"{start:%Y-%m-%d %H:%M} ～ {end:%Y-%m-%d %H:%M}（1時間ごと・終了時刻を含まない）")
        if not any(calls for _, calls, _ in points):
            t.p("この期間に呼び出しはありません。")
            return
        peak = max(points, key=lambda point: point[1])
        t.p(f"最多：{peak[0]:%Y-%m-%d %H:%M} UTC · {peak[1]:,} 件", classes="department-trend-peak")
        with t.div(classes="department-trend-bars", aria_hidden="true"):
            for at, calls, _ in points:
                t.span(
                    title=f"{at:%H:%M} UTC · {calls:,} 件",
                    style=f"--height:{100 * calls / peak[1]:.2f}%",
                )
        with t.div(classes="department-trend-axis", aria_hidden="true"):
            for at, _, _ in points[::4]:
                t.span(f"{at:%H}時")
        with t.details():
            t.summary("時間帯別の内訳")
            with t.table(aria_label="時間帯別の利用実績（UTC）"):
                with t.thead(), t.tr():
                    for title in ("開始時刻（UTC）", "呼び出し", "エラー"):
                        t.th(title, scope="col")
                with t.tbody():
                    for at, calls, errors in points:
                        with t.tr():
                            t.th(f"{at:%m-%d %H:%M}", scope="row")
                            t.td(str(calls))
                            t.td(str(errors))
