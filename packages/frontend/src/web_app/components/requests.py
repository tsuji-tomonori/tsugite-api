"""利用申請の状態と審査操作を表示する。"""

from __future__ import annotations

from typing import Any
from urllib.parse import urlencode

from actions.requests import (
    WITHDRAW_EFFECT,
    approve_access_stage,
    decide,
    save_guidelines,
    withdraw_from_dialog,
    withdrawal_target,
)
from actions.task_board import task_path
from content.access_log_display import local_time
from content.button_style import button_classes
from content.input_rules import input_rule
from content.portal_labels import ACTIONS, LABEL, REQUEST_ACTIONS, WITHDRAW
from js import document
from puepy import t
from routing.portal_navigation import go
from runtime.portal_ui import action, ctx, route_params

from components import product_views
from components.catalog import asset_icon
from components.controls import btn, field
from components.list_layout import result_table
from components.operation_area import operation_area
from components.request_progress import approval_timeline, request_progress, request_status
from components.review_flow import flow_editor
from components.work_tabs import task_tabs


def personal_requests() -> None:
    """本人の申請を先に示し、所属先の利用権も確認できるようにする。"""
    task_tabs("mine")
    subject = ctx["me"]["subject"]
    own: list[dict[str, Any]] = []
    shared: list[dict[str, Any]] = []
    for row in ctx["rows"]:
        (own if (row.get("applicant") or row.get("subject")) == subject else shared).append(row)
    with t.div(classes="my-request-tables"):
        rights_page(False, own, subject=subject)
        if shared:
            with t.details(classes="box"):
                t.summary(f"所属プロジェクトの申請・利用権（{len(shared)}件）")
                rights_page(False, shared, subject=subject)


def pending_review(row: dict[str, Any], viewer: str) -> dict[str, Any] | None:
    """担当が分かる段階に絞り、判断できない申請は閲覧だけにする。"""
    if not viewer:
        return None
    stages = row.get("tasks")
    if not isinstance(stages, list):
        return None
    allowed = {
        stage["node"]
        for stage in stages
        if isinstance(stage, dict)
        and type(stage.get("node")) is int
        and "subject" in stage
        and product_views.stage_is_actionable(stage, viewer)
    }
    if not allowed:
        return None
    if row.get("reviewable") or row.get("application", {}).get("flow"):
        reviewable = [node for node in row.get("reviewable", []) if node in allowed]
        return {**row, "reviewable": reviewable} if reviewable else None
    return row


def withdrawal_dialog(row: dict[str, Any]) -> None:
    """本人の申請を選んだまま、取下げの対象と理由を画面内で確認する。"""
    dialog_id = "withdraw-confirm-" + row["id"]
    draft_id = "reason-" + row["id"]
    reason_id = "withdraw-reason-" + row["id"]
    title_id = dialog_id + "-title"

    def open_dialog(event: Any) -> None:
        if ctx["busy"]:
            return
        event.preventDefault()
        document.getElementById(reason_id).value = document.getElementById(draft_id).value
        document.getElementById(dialog_id).showModal()
        document.getElementById(reason_id).focus()

    def cancel(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            document.getElementById(draft_id).value = document.getElementById(reason_id).value
            document.getElementById(dialog_id).close()

    def submit(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            action(withdraw_from_dialog, row, reason_id)(event)

    t.button(WITHDRAW.button, type="button", classes=button_classes("danger"), on_click=open_dialog)
    with t.dialog(
        id=dialog_id,
        classes="managed-grants-dialog",
        aria_labelledby=title_id,
        on_cancel=cancel,
    ):
        t.h3("申請を取り下げますか？", id=title_id)
        t.p(withdrawal_target(row))
        t.p(WITHDRAW_EFFECT)
        with t.form(on_submit=submit):
            field(
                "確定時に記録する理由", reason_id, textarea=True, required=input_rule("decision-reason")
            )
            with t.div(classes="actions"):
                t.button("キャンセル", type="button", classes=button_classes("view"), on_click=cancel)
                t.button("取り下げる", type="submit", classes=button_classes("danger"))


def rights_page(incoming: bool, rows: list[dict[str, Any]], *, subject: str | None = None) -> None:
    """申請の向きに応じて状態と判断欄を描画する。"""
    if not rows:
        t.p("申請はありません。", classes="muted")
        return
    if incoming:
        rows = sorted(rows, key=lambda row: row["status"] != "pending")
        t.p(
            "　".join(
                f"{LABEL[status]} {sum(row['status'] == status for row in rows)}件"
                for status in dict.fromkeys(row["status"] for row in rows)
            )
        )
    with result_table(
        "届いた申請" if incoming else "自分の申請",
        ("API", "プロジェクト・環境・状態", "申請内容", "操作")
        if incoming
        else ("API", "利用先・環境", "申請状況", "申請内容", "操作"),
        stacked_rows="" if incoming else "request-list",
    ):
        for offset, row in enumerate(rows):
            is_applicant = bool(subject and (row.get("applicant") or row.get("subject")) == subject)
            review = (
                pending_review(row, subject or "") if incoming and row["status"] == "pending" else None
            )
            with t.tr(role="row"):
                name = row.get("asset_name") or row["asset_id"]
                with t.th(name, scope="row", role="rowheader"):
                    if not incoming:
                        asset_icon(name)
                context = f"{row['project']} · {LABEL[row['environment']]}"
                if incoming:
                    t.td(f"{context} · {LABEL[row['status']]}", classes=row["status"])
                else:
                    t.td(context, role="cell")
                    with t.td(role="cell"):
                        request_status(row)
                with t.td(role="cell"):
                    if row.get("applicant"):
                        t.p(
                            ("個人申請" if row.get("subject") else "プロジェクト申請")
                            + "　申請者 "
                            + row["applicant"]
                        )
                    t.p("利用目的　" + row["reason"])
                    if review and review.get("reviewable"):
                        product_views.review_node_field(review, False)
                    elif incoming and (stage := row.get("stage")):
                        t.p(product_views.step_label(stage) + "の承認待ち")
                    evidence = row.get("application", {})
                    for decision in evidence.get("decisions", []) if incoming else []:
                        t.p(
                            product_views.step_label(decision["stage"])
                            + " · "
                            + ACTIONS[decision["action"]]
                            + " · "
                            + decision["actor"]
                            + "　"
                            + decision["reason"]
                        )
                    if evidence.get("terms_accepted"):
                        with t.details():
                            t.summary("同意済みの利用規約")
                            t.p(evidence["terms"], classes="terms-text")
                    for label, answer in evidence.get("answers", {}).items():
                        t.p(label + "　" + answer)
                    if row.get("decision_reason"):
                        t.p("判断理由　" + row["decision_reason"], classes="decision")
                with t.td(role="cell"):
                    acts: tuple[str, ...]
                    if incoming:
                        acts = ("approve", "reject") if review else ()
                        if row["status"] == "approved":
                            acts = ("revoke",)
                        elif row["status"] == "pending" and not review:
                            t.p("判断できる担当段階がありません。", classes="muted")
                    else:
                        acts = ("withdraw",) if is_applicant and row["status"] == "pending" else ()
                    if acts:
                        label = REQUEST_ACTIONS[acts[0]].reason
                        field(
                            f"{row.get('asset_name') or row['asset_id']}の{label}",
                            "reason-" + row["id"],
                            required=input_rule("decision-reason"),
                        )
                        if review and "approve" in acts:
                            btn(
                                REQUEST_ACTIONS["approve"].button,
                                approve_access_stage,
                                review,
                                "reason-" + row["id"],
                                intent="execute",
                            )
                        with operation_area("申請・利用権の変更"):
                            for op in acts:
                                if op == "withdraw":
                                    withdrawal_dialog(row)
                                elif op != "approve":
                                    btn(
                                        REQUEST_ACTIONS[op].button,
                                        decide,
                                        review or row,
                                        op,
                                        intent="danger",
                                    )
                    if not incoming and is_applicant and row["status"] == "rejected":
                        t.a(
                            "内容を修正して再申請",
                            href="#/apply/" + row["asset_id"] + "?" + urlencode({"reapply": row["id"]}),
                        )
                    if not incoming and row["status"] == "approved":
                        with t.div(classes="btn-grouping"):
                            btn("APIを開く", go, "api/" + row["asset_id"], intent="view")
                            btn("APIクライアントで開く", go, "console/" + row["asset_id"], intent="view")
            if not incoming:
                with t.tr(role="row"), t.td(colspan="5", role="cell"):
                    if offset == 0:
                        approval_timeline(row)
                    request_progress(row, timeline_inside=offset > 0)


def inbox() -> None:
    """公開の審査と利用申請を表示する。"""
    if ctx["me"].get("admin"):
        policy = ctx.get("publication_policy", {})
        units = ctx.get("policy_directory", {}).get("units", [])

        def manage(event: Any) -> None:
            target = event.target
            if target.getAttribute("data-add") == "step":
                template = document.getElementById("publication-template").firstElementChild
                document.getElementById("publication-steps").appendChild(template.cloneNode(True))
            elif target.getAttribute("data-remove") == "step":
                target.closest(".approval-step").remove()

        def switch_flow(event: Any) -> None:
            visual = str(event.target.value) == "flow"
            document.getElementById("publication-visual").hidden = not visual
            document.getElementById("publication-serial").hidden = visual

        with t.details(
            classes="box",
            open=route_params().get("settings") == "publication",
            on_click=manage,
            on_change=product_views.change_step_target,
        ):
            t.summary("提供ガイドラインと公開承認の設定")
            t.p(f"保存済みの設定：版 {policy.get('revision', 0)}", id="publication-saved-revision")
            field(
                "提供ガイドライン",
                "publication-guidelines",
                textarea=True,
                text=policy.get("guidelines", ""),
            )
            field(
                "公開承認の編集方法",
                "publication-mode",
                options=[("serial", "順番を指定"), ("flow", "図で承認フローを組む")],
                text="flow" if policy.get("flow") else "serial",
                on_change=switch_flow,
            )
            with t.div(id="publication-visual", hidden=not policy.get("flow")):
                flow_editor(
                    "publication",
                    policy.get("flow") or product_views.serial_flow(policy.get("steps") or ["admin"]),
                    product_views.approval_options(),
                )
            with t.div(id="publication-serial", hidden=bool(policy.get("flow"))):
                t.p("上から順に承認を求めます。保存後に届く公開申請から適用します。")
                with t.div(id="publication-steps"):
                    for step in policy.get("steps", ["admin"]):
                        product_views.step_row(step, units)
                with t.div(id="publication-template", hidden=True):
                    product_views.step_row("admin", units)
                t.button(
                    "承認段階を追加", type="button", classes=button_classes("view"), data_add="step"
                )
            btn("提供ガイドラインと承認順を保存", save_guidelines, intent="execute")
    t.h2("公開申請")
    with t.ul():
        for asset in ctx.get("publication_requests", []):
            with t.li():
                stages = [stage for stage in asset.get("tasks", []) if stage.get("task_id")]
                for stage in stages:
                    t.a(
                        asset["name"],
                        href=task_path("REV-" + stage["task_id"], "publication/" + asset["id"]),
                    )
                    t.small(f"第{stage['node'] + 1}段階")
                if not stages:
                    t.a(asset["name"], href="#/api/" + asset["id"])
                if asset.get("applicant"):
                    t.span("申請者　" + asset["applicant"])
                if asset.get("submitted_at"):
                    t.span("申請日　" + local_time(asset["submitted_at"]))
    if not ctx.get("publication_requests"):
        t.p("現在、判断を待っている公開申請はありません。")
    t.h2("利用申請")
    rights_page(True, ctx["rows"], subject=ctx["me"].get("subject"))
