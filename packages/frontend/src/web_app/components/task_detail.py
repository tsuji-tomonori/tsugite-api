"""選んだタスクの内容と現在の担当段階の操作を表示する。"""

from collections.abc import Awaitable, Callable
from typing import Any

from actions.decision_confirmation import confirmed_approval
from actions.inquiries import reply_inquiry
from actions.listing_data import review_publication
from actions.requests import confirm_access_stage, decide
from actions.task_board import (
    choose_assignee,
    confirm_answer,
    process_card,
    save_assignee,
)
from apis import client
from content.access_log_display import local_time
from content.button_style import button_classes
from content.input_rules import input_rule
from content.openapi_fields import resolve
from content.portal_labels import ACTIONS, LABEL
from js import document
from puepy import t
from runtime.portal_ui import action, ctx, value

from components.catalog import asset_icon
from components.controls import btn, field
from components.operation_area import operation_area
from components.product_views import (
    publication_progress,
    publication_status,
    review_node_field,
    stage_is_actionable,
    step_label,
)
from components.request_progress import request_progress, request_status, reviewer


def drag_start(event: Any) -> None:
    """移動元カードの確定ボタンを識別する。"""
    ctx["dragged_task"] = event.currentTarget.id
    event.dataTransfer.setData("application/x-tsugite-task", event.currentTarget.id)
    event.dataTransfer.effectAllowed = "move"


def drag_end(_event: Any) -> None:
    """取り消したドラッグの識別子を破棄する。"""
    ctx.pop("dragged_task", None)


def drag_over(event: Any) -> None:
    """ボード内のカードだけを受け入れる。"""
    if ctx.get("dragged_task"):
        event.preventDefault()
        event.dataTransfer.dropEffect = "move"


def drop_task(event: Any) -> None:
    """表示中のカードにある確定ボタンと同じ操作を実行する。"""
    event.preventDefault()
    key = event.dataTransfer.getData("application/x-tsugite-task")
    if not key or key != ctx.pop("dragged_task", None):
        return
    card = document.getElementById(key)
    if card and card.matches(".task-detail .task-operation[draggable=true]"):
        button = card.querySelector(".task-submit")
        if button:
            if button.hasAttribute("data-approval-confirmation"):
                button.focus()
            button.click()


def submit(
    label: str, fn: Callable[..., Awaitable[bool | None]], *args: Any, retain_approval: bool = False
) -> None:
    """ドラッグとタップ・キーボードに共通の確定操作を置く。"""
    t.button(
        label,
        type="button",
        classes=button_classes("execute") + " task-submit",
        on_click=action(confirm_access if retain_approval else process_card, ctx["board"], fn, *args),
        **({"data_approval_confirmation": "true"} if fn is approve_stage else {}),
    )


async def confirm_access(
    board: dict[str, Any], operation: Callable[..., Awaitable[bool | None]], *args: Any
) -> None:
    """利用審査の承認だけは、同じ最終判断を一覧内に引き継ぐ。"""
    await process_card(board, operation, *args, approved_detail=approved_access_detail)


async def approve_stage(
    row: dict[str, Any], publication: bool, field_id: str, node: int | None
) -> bool | None:
    """理由を入力した後、選択中の段階の承認を確認してから送信する。"""
    if not publication:
        return await confirm_access_stage(row, field_id, node)
    reason = value(field_id)
    if not reason:
        raise client.FieldError({field_id: "公開判断の理由を入力してください。"})
    title = row.get("name") or row.get("asset_name") or row["id"]
    if confirmed_approval(review_kind(True), title, node, reason):
        await review_publication(row, True, field_id, node)
    return None


def drop_target() -> None:
    """詳細をドラッグした場合も同じ確定操作を呼び出す。"""
    with t.div(classes="task-drop", on_dragover=drag_over, on_drop=drop_task):
        t.strong("ここにドラッグしてこの段階を確定")


def assignment_field(row: dict[str, Any], stage: dict[str, Any], kind: str, field_id: str) -> None:
    """宛先・担当者と、段階に応じた所属者の選択肢を表示する。"""
    if project := stage.get("project"):
        who = stage.get("subject")
        label = "自分の担当" if who and who == ctx["me"]["subject"] else stage.get("label") or "未割当"
        t.p(f"プロジェクト宛て　{project} ／ {label}")
        params = dict(kind=kind, key=row["id"], revision=row["revision"], node=stage["node"])
        people = ctx["board"].get("candidates", {}).get(field_id)
        if people is None:
            btn(
                "担当者を変更",
                process_card,
                ctx["board"],
                choose_assignee,
                params,
                field_id,
                intent="view",
            )
        else:
            field(
                "担当者",
                field_id,
                rule="task-assignee",
                options=[
                    ("", "未割当"),
                    *[(p["subject"], p.get("full_name") or p["username"]) for p in people],
                ],
                text=who or "",
            )
            btn(
                "担当を保存",
                process_card,
                ctx["board"],
                save_assignee,
                params,
                field_id,
                intent="execute",
            )
    elif stage["reviewer"].startswith("person/"):
        t.p("個人宛て　自分の担当")
    else:
        t.p("承認先　" + step_label(stage["reviewer"]))


def publication_material(row: dict[str, Any]) -> None:
    """閲覧可能な仕様と公開審査時点で確認できる接続状態を表示する。"""
    detail = (ctx.get("board") or {}).get("review_asset", {})
    failed = (ctx.get("board") or {}).get("failed_check")
    if failed and failed[:2] == (row["id"], row.get("revision")):
        t.p("直前の最終承認時に接続を確認できませんでした。" + failed[2])
    else:
        t.p("接続確認は最終承認時に実行します。成功した結果はまだ記録されていません。")
    if detail.get("id") != row["id"]:
        t.p("このタスクから参照できるAPI仕様はありません。")
        return
    if detail.get("revision") != row["revision"]:
        t.p("審査対象の改訂と現在の資料が一致しません。タスクを読み直してください。")
        return
    t.p(f"審査に使う改訂番号　{row['revision']}")
    t.p("OpenAPIに記載されたAPI版　" + (detail["spec"].get("info", {}).get("version") or "—"))
    t.p("公開対象の環境　" + ("、".join(LABEL[env] for env in detail["environments"]) or "—"))
    publication_progress(detail)
    t.p("公開責任者　" + (detail.get("responsible_label") or detail["owner"]))
    if detail.get("publication_guidelines"):
        t.p(detail["publication_guidelines"])
    with t.details(classes="box"):
        t.summary("API仕様と操作一覧")
        spec = detail["spec"]
        allowed = detail.get("allowed_operations")
        for path, raw in spec.get("paths", {}).items():
            item = resolve(spec, raw)
            if isinstance(item, dict):
                for method in ("get", "post", "put", "patch", "delete", "head", "options", "trace"):
                    name = method.upper() + " " + path
                    if method in item and (allowed is None or name in allowed):
                        t.p(name + "　" + str(item[method].get("summary", "")))
    t.a("申請の詳細", href="#/api/" + row["id"])


def _next_saved_access_stage(row: dict[str, Any], stage: dict[str, Any]) -> None:
    """順次審査の保存済み担当だけを、判断理由の近くで示す。"""
    evidence = row.get("application", {})
    steps = evidence.get("steps", ())
    index = stage.get("node")
    if (
        evidence.get("flow")
        or row["status"] != "pending"
        or not isinstance(steps, list)
        or type(index) is not int
        or not 0 <= index < len(steps) - 1
        or index != len(evidence.get("decisions", ()))
        or steps[index] != stage.get("reviewer")
    ):
        return
    following = steps[index + 1]
    if not isinstance(following, str) or not following:
        return
    t.p(f"次の承認担当　第{index + 2}段階　{reviewer(following)}")
    if following == "provider" and index + 2 == len(steps):
        t.p("提供者が最終承認すると利用を開始できます。", role="note")


def review_detail(row: dict[str, Any], publication: bool, stage: dict[str, Any]) -> None:
    """宛先と現在の段階を示し、担当者が判断できるカードを表示する。"""
    key = row["id"]
    kind = "publication" if publication else "access"
    card_id = f"{kind}-{key}-{stage.get('node', 0)}"
    actionable = stage_is_actionable(stage, ctx["me"].get("subject", ""))
    drag = {"draggable": "true", "on_dragstart": drag_start, "on_dragend": drag_end}
    classes = "task-operation" if publication else "task-operation task-access-review"
    with t.article(classes=classes, id=card_id, **(drag if actionable else {})):
        with t.div(classes="task-subject"):
            title = row["name"] if publication else row["asset_name"]
            asset_icon(title)
            with t.div():
                t.span(review_kind(publication), classes="task-kind")
                t.h2(title)
            if not publication:
                with t.div(classes="task-progress"):
                    request_status(row)
        if stage:
            with t.div(classes="task-assignment"):
                assignment_field(row, stage, kind, "assignee-" + card_id)
                t.small(f"第{stage['node'] + 1}段階　" + step_label(stage["reviewer"]))
        else:
            review_node_field(row, publication)
        if publication:
            t.p(publication_status(row))
            if row.get("applicant"):
                t.p("申請者　" + row["applicant"])
            if row.get("submitted_at"):
                t.p("申請日　" + local_time(row["submitted_at"]))
            t.small("受付番号 " + key)
            if row.get("summary"):
                t.p(row["summary"])
            publication_material(row)
        else:
            with t.section(classes="task-request", aria_label="利用目的と承認範囲"):
                if row.get("applicant"):
                    t.p("申請者　" + row["applicant"])
                t.p("申請元　" + row["project"] + " · " + LABEL[row["environment"]])
                target = "申請者本人のみ" if row.get("subject") else "申請元プロジェクト全員"
                t.p("承認した場合の対象　" + target)
                t.p("利用目的　" + row["reason"], classes="chat-text")
            with t.div(classes="task-reference"):
                request_progress(row)
                t.small("受付番号 " + key)
        if actionable:
            reason = "reason-" + card_id
            node = stage.get("node") if row.get("reviewable") else None
            if publication:
                field("判断理由", reason, textarea=True, required=input_rule("publication-reason"))
                with t.div(classes="btn-grouping"):
                    submit("この段階を承認", approve_stage, row, True, reason, node)
                    with operation_area("申請の却下"):
                        btn(
                            "却下",
                            process_card,
                            ctx["board"],
                            review_publication,
                            row,
                            False,
                            reason,
                            node,
                            intent="danger",
                        )

            else:
                field("判断理由", reason, textarea=True, required=input_rule("decision-reason"))
                _next_saved_access_stage(row, stage)
                with t.div(classes="btn-grouping"):
                    submit(
                        "この段階を承認", approve_stage, row, False, reason, node, retain_approval=True
                    )
                    with operation_area("申請の却下"):
                        btn(
                            "却下",
                            process_card,
                            ctx["board"],
                            decide,
                            row,
                            "reject",
                            reason,
                            node,
                            intent="danger",
                        )

    if actionable:
        drop_target()


def inquiry_detail(row: dict[str, Any], actionable: bool) -> None:
    """質問と回答状況を受付番号に結び付けて表示する。"""
    key = row["inquiry_id"]
    with t.article(
        classes="task-operation",
        id="inquiry-" + key,
        **(
            {"draggable": "true", "on_dragstart": drag_start, "on_dragend": drag_end}
            if actionable
            else {}
        ),
    ):
        t.span("問い合わせ", classes="task-kind")
        t.h2(row["question"], classes="chat-text")
        t.small("受付番号 " + key)
        t.p("自分の問い合わせ" if row.get("own") else "運営宛て")
        if actionable:
            field("回答", "reply-" + key, textarea=True, required=input_rule("inquiry-reply"))
            submit("回答を送信", reply_inquiry, key)
        elif row["answer"]:
            t.p("回答済み")
            t.p(row["answer"], classes="chat-text")
            if row.get("awaiting_confirmation") and row.get("own"):
                btn(
                    "回答を確認して完了",
                    process_card,
                    ctx["board"],
                    confirm_answer,
                    key,
                    intent="execute",
                )
        else:
            t.p("運営の回答待ち")

    if actionable:
        drop_target()


def history_detail(row: dict[str, Any]) -> None:
    """判断済みの段階に記録された対象と理由を表示する。"""
    with t.article(classes="task-operation"):
        t.span(review_kind(row["action"].startswith("publication.")), classes="task-kind")
        t.h2(row["name"])
        t.p(row["project"] + " · " + LABEL.get(row["environment"], "公開"))
        t.p("自分の判断　" + ACTIONS.get(row["action"], "判断済み"))
        if row["action"] == "step.approve":
            scope = {"personal": "本人のみ", "project": "プロジェクト全員"}
            t.p("申請者：" + (row.get("review_applicant") or "未記録"))
            t.p("利用目的：" + (row.get("review_purpose") or "未記録"))
            t.p("申請範囲：" + scope.get(str(row.get("review_scope")), "未記録"))
            t.p("判断直後の次の承認担当：" + (row.get("review_next_stage") or "未記録"))
            t.p("途中承認のため、この時点では利用権はまだ付与されていません。")
        t.p(row["detail"], classes="chat-text")
        t.small(local_time(row["at"]))


def approved_access_detail(row: dict[str, Any]) -> None:
    """同じ受付の確定理由を再編集できない結果として表示する。"""
    with t.section(aria_label="最終承認の結果"):
        t.p("承認済み・完了", classes="task-completion-label")
        history_detail(row)


def review_kind(publication: bool) -> str:
    """審査の種類を一覧と詳細で同じ名称にする。"""
    return "公開承認依頼" if publication else "利用承認依頼"
