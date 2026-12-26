"""利用申請に保存された承認順と判断履歴を表で表示する。"""

from __future__ import annotations

from typing import Any

from content.access_log_display import local_time
from content.portal_labels import LABEL
from puepy import t

from components.list_layout import result_table
from components.product_views import step_label
from components.review_flow import STATUS


def graph_progress(evidence: dict[str, Any]) -> list[tuple[dict[str, Any], str]]:
    """申請時の各段階と現在の状態を表示順に返す。"""
    return [
        (node, STATUS[state]) for node, state in zip(evidence["flow"], evidence["states"], strict=True)
    ]


def reviewer(step: str) -> str:
    """承認担当を表示し、名簿にない個別指定は担当種別と識別子で示す。"""
    label = step_label(step)
    if label == step:
        if step.startswith("person/"):
            return "指名ユーザー " + step.removeprefix("person/")
        if step.startswith("unit/"):
            return step.removeprefix("unit/") + "のリーダー"
    return label


def request_status(row: dict[str, Any]) -> None:
    """一覧に申請状態と現在の段階番号・担当を示す。"""
    status = row["status"]
    evidence = row.get("application", {})
    steps = evidence.get("steps", [])
    t.strong(LABEL[status], classes=status)
    current = len(evidence.get("decisions", []))
    if evidence.get("flow"):
        if status == "pending":
            pending = graph_progress(evidence)
            t.p(
                "承認待ち　"
                + "・".join(
                    f"第{index}段階　{reviewer(node['reviewer'])}"
                    for index, (node, state) in enumerate(pending, start=1)
                    if state == "承認待ち"
                )
            )
        return
    if status == "pending" and steps and current < len(steps):
        t.p(f"{current + 1}/{len(steps)}段階　{reviewer(steps[current])}")
    elif status == "pending" and evidence.get("route") == "legacy":
        t.p("提供者または委任先が審査")


def approval_timeline(row: dict[str, Any]) -> None:
    """判断は記録順に、並行して待っている段階は一つの現在地にまとめて示す。"""
    status = row["status"]
    evidence = row.get("application", {})
    decisions = evidence.get("decisions", [])
    steps = evidence.get("steps", [])

    def point(label: str, state: str, detail: str = "", moment: str = "") -> None:
        with t.li(classes="route-" + state, aria_current="step" if state == "current" else "false"):
            with t.div():
                t.strong(label)
                if detail:
                    t.small(detail)
                if moment:
                    t.time(local_time(moment), datetime=moment)

    with t.ol(classes="approval-timeline", aria_label="申請から利用開始までの経過"):
        point("申請済み", "done", row.get("applicant") or "", evidence.get("submitted_at", ""))
        for index, decision in enumerate(decisions):
            stage = decision.get("node", index) + 1
            rejected = decision["action"] == "reject"
            point(
                f"第{stage}段階 " + ("却下" if rejected else "承認済み"),
                "ended" if rejected else "done",
                reviewer(decision["stage"]) + " · " + decision["actor"],
                decision.get("at", ""),
            )
        if status == "pending":
            if evidence.get("flow"):
                current = "、".join(
                    f"第{i}段階 {reviewer(node['reviewer'])}"
                    for i, (node, state) in enumerate(graph_progress(evidence), start=1)
                    if state == "承認待ち"
                )
            elif len(decisions) < len(steps):
                current = f"{len(decisions) + 1} / {len(steps)}段階 " + reviewer(steps[len(decisions)])
            elif evidence.get("route") == "legacy":
                current = "提供者または委任先"
            else:
                current = reviewer(row["stage"]) if row.get("stage") else ""
            point("承認を待っています", "current", current)
            point("利用開始", "next")
        elif status in ("approved", "revoked"):
            if not decisions:
                if evidence.get("route") == "auto":
                    point("自動承認", "done")
                elif evidence.get("route") == "legacy":
                    point("承認済み", "done", "商品共通の承認ルール")
                else:
                    point("経路の記録なし", "next")
            point("利用開始", "done")
            if status == "revoked":
                point("利用権の取消", "ended")
        elif not any(d["action"] == "reject" for d in decisions):
            point("申請の取下げ" if status == "withdrawn" else "申請の却下", "ended")


def request_progress(row: dict[str, Any], *, timeline_inside: bool = False) -> None:
    """一覧の全列を使い、申請時の承認順と各段階の判断を表示する。"""
    status = row["status"]
    evidence = row.get("application", {})
    steps = evidence.get("steps", [])
    decisions = evidence.get("decisions", [])
    current = len(decisions)
    with t.details():
        t.summary("承認経路")
        if timeline_inside:
            approval_timeline(row)
        if evidence.get("flow"):
            records = {d["node"]: d for d in decisions}
            with result_table("承認経路", ("段階", "承認担当", "状態", "判断者・理由")):
                for i, (node, state) in enumerate(graph_progress(evidence)):
                    decision = records.get(i, {})
                    with t.tr():
                        t.th(str(i + 1), scope="row")
                        t.td(reviewer(node["reviewer"]))
                        t.td(
                            "却下"
                            if decision.get("action") == "reject"
                            else "終了"
                            if status != "pending" and state == "承認待ち"
                            else state
                        )
                        t.td((decision["actor"] + "　" + decision["reason"]) if decision else "—")
            return
        if not steps:
            route = evidence.get("route")
            if route == "auto":
                t.p("自動承認（担当者による審査なし）")
            elif route == "legacy":
                t.p("商品共通の承認ルール")
                if status == "pending":
                    t.p("提供者または委任先の判断を待っています。")
            else:
                t.p("この申請には承認経路の記録がありません。")
            return
        with result_table("承認経路", ("段階", "承認担当", "状態", "判断者・理由")):
            for index, step in enumerate(steps):
                decision = decisions[index] if index < len(decisions) else {}
                waiting = status == "pending" and index == current
                with t.tr():
                    t.th(str(index + 1), scope="row")
                    t.td(reviewer(step))
                    with t.td():
                        if waiting:
                            t.strong("承認待ち", aria_current="step")
                        elif decision:
                            t.span("却下" if decision["action"] == "reject" else "承認済み")
                        elif (
                            status == "rejected"
                            and index == current
                            and all(d["action"] == "approve" for d in decisions)
                        ):
                            # 提供条件の変更などで、担当者の判断を待たずに審査が終了した。
                            t.span("終了")
                        else:
                            t.span("未到達" if index != current or status != "withdrawn" else "取下げ")
                    t.td(f"{decision['actor']}　{decision['reason']}" if decision else "—")
