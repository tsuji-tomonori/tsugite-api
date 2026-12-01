"""承認依頼と問い合わせを担当状態ごとのカードで表示する。"""

from collections.abc import Awaitable, Callable
from typing import Any

from actions.inquiries import reply_inquiry
from actions.listing_data import review_publication
from actions.requests import decide
from actions.task_board import (
    board_page,
    change_review_scope,
    choose_assignee,
    confirm_answer,
    process_card,
    save_assignee,
)
from content.access_log_display import local_time
from content.button_style import button_classes
from content.input_rules import input_rule
from content.portal_labels import ACTIONS, LABEL
from js import document
from puepy import t
from routing.portal_navigation import load
from runtime.portal_ui import action, ctx

from components.controls import btn, field
from components.product_views import publication_status, review_node_field, step_label
from components.request_progress import request_status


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
    if card and card.matches(".task-board .task-card[draggable=true]"):
        card.querySelector(".task-submit").click()


def submit(label: str, fn: Callable[..., Awaitable[None]], *args: Any) -> None:
    """ドラッグとタップ・キーボードに共通の確定操作を置く。"""
    t.button(
        label,
        type="button",
        classes=button_classes("execute") + " task-submit",
        on_click=action(process_card, ctx["board"], fn, *args),
    )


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


def review_card(row: dict[str, Any], publication: bool, stage: dict[str, Any]) -> None:
    """宛先と現在の段階を示し、担当者が判断できるカードを表示する。"""
    key = row["id"]
    kind = "publication" if publication else "access"
    card_id = f"{kind}-{key}-{stage.get('node', 0)}"
    actionable = not stage.get("subject") or stage["subject"] == ctx["me"]["subject"]
    drag = {"draggable": "true", "on_dragstart": drag_start, "on_dragend": drag_end}
    with t.article(classes="task-card", id=card_id, **(drag if actionable else {})):
        t.span("公開承認依頼" if publication else "利用承認依頼", classes="task-kind")
        t.h3(row["name"] if publication else row["asset_name"])
        if stage:
            assignment_field(row, stage, kind, "assignee-" + card_id)
            t.small(f"第{stage['node'] + 1}段階　" + step_label(stage["reviewer"]))
        else:
            review_node_field(row, publication)
        if publication:
            t.p(publication_status(row))
            t.a("申請の詳細", href="#/api/" + key)
        else:
            t.p("申請元　" + row["project"] + " · " + LABEL[row["environment"]])
            request_status(row)
            t.p(row["reason"], classes="chat-text")
            t.a("申請の詳細", href="#/inbox")
        if actionable:
            reason = "reason-" + card_id
            node = stage.get("node") if row.get("reviewable") else None
            if publication:
                field("判断理由", reason, required=input_rule("publication-reason"))
                with t.div(classes="btn-grouping"):
                    submit("この段階を承認", review_publication, row, True, reason, node)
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
                field("判断理由", reason, required=input_rule("decision-reason"))
                with t.div(classes="btn-grouping"):
                    submit("この段階を承認", decide, row, "approve", reason, node)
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


def inquiry_card(row: dict[str, Any], actionable: bool) -> None:
    """質問と回答状況を受付番号に結び付けて表示する。"""
    key = row["inquiry_id"]
    with t.article(
        classes="task-card",
        id="inquiry-" + key,
        **(
            {"draggable": "true", "on_dragstart": drag_start, "on_dragend": drag_end}
            if actionable
            else {}
        ),
    ):
        t.span("問い合わせ", classes="task-kind")
        t.h3(row["question"], classes="chat-text")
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


def pager(label: str, source: str, rows: list[dict[str, Any]]) -> None:
    """問い合わせと判断履歴を個別にページ移動する。"""
    offset = ctx["board"]["offsets"].get(source, 0)
    if offset or len(rows) > 20:
        with t.nav(aria_label=label, classes="btn-grouping"):
            t.span(f"{label}　{offset // 20 + 1}ページ")
            if offset:
                btn("前へ", board_page, source, offset - 20, intent="view")
            if len(rows) > 20:
                btn("次へ", board_page, source, offset + 20, intent="view")


def task_board() -> None:
    """受信タスクと自分の判断履歴を業務上の状態に沿って並べる。"""
    t.a("通知一覧に戻る", href="#/notifications")
    board = ctx.get("board")
    if board is None:
        btn("再読み込み", load, intent="view")
        return
    admin = ctx["me"]["admin"]
    unanswered = board["unanswered"][:20]
    answered = board["answered"][:20]
    reviews = board["reviews"][:20]
    tasks = [
        (row, publication, stage)
        for publication, source in ((True, "publications"), (False, "grants"))
        for row in board[source]
        for stage in (row.get("tasks") or [{}])
    ]
    scope = board.get("scope", "all")
    projects = sorted({stage["project"] for _, _, stage in tasks if stage.get("project")})
    names = ctx["me"].get("known_project_labels", {})
    if scope not in {"all", "mine"} and scope.removeprefix("project/") not in projects:
        scope = "all"
    field(
        "審査タスクの表示",
        "review-scope",
        options=[
            ("all", "すべての宛先"),
            ("mine", "自分の担当"),
            *[("project/" + key, names.get(key, key)) for key in projects],
        ],
        text=scope,
        on_change=action(change_review_scope),
    )
    if scope == "mine":
        viewer = ctx["me"].get("subject", "")
        tasks = [
            card
            for card in tasks
            if card[2].get("subject") == viewer or card[2].get("reviewer") == "person/" + viewer
        ]
    elif scope.startswith("project/"):
        tasks = [card for card in tasks if card[2].get("project") == scope.removeprefix("project/")]
    t.p("判断理由または回答を入力し、カード内のボタンか「この段階を確定」へのドラッグで送信します。")
    with t.div(classes="task-drop", on_dragover=drag_over, on_drop=drop_task):
        t.strong("この段階を確定")
    with t.div(classes="task-board"):
        for title, assigned in (("要対応", False), ("担当中", True)):
            with t.section(aria_label=title, classes="task-lane"):
                t.h2(title)
                cards = [card for card in tasks if bool(card[2].get("subject")) == assigned]
                incoming = unanswered if admin and not assigned else []
                t.p(f"このページのタスク {len(cards) + len(incoming)}件")
                for row, publication, stage in cards:
                    review_card(row, publication, stage)
                for row in incoming:
                    inquiry_card(row, True)
        if not admin:
            with t.section(aria_label="回答待ち", classes="task-lane"):
                t.h2("回答待ち")
                for row in unanswered:
                    inquiry_card(row, False)
                if not unanswered:
                    t.p("回答待ちの問い合わせはありません。", classes="muted")
        with t.section(aria_label="利用者確認待ち", classes="task-lane"):
            t.h2("利用者確認待ち")
            t.p("問い合わせた本人が回答を確認すると完了します。")
            for row in answered:
                if row.get("awaiting_confirmation"):
                    inquiry_card(row, False)
        with t.section(aria_label="完了", classes="task-lane task-done"):
            t.h2("完了")
            t.p("最終承認・却下した申請と、確認が終わった問い合わせです。")
            for row in answered:
                if not row.get("awaiting_confirmation"):
                    inquiry_card(row, False)
            for row in reviews:
                if not row.get("final", True):
                    continue
                with t.article(classes="task-card"):
                    publication = row["action"].startswith("publication.")
                    t.span("公開承認依頼" if publication else "利用承認依頼", classes="task-kind")
                    t.h3(row["name"])
                    t.p(row["project"] + " · " + LABEL.get(row["environment"], "公開"))
                    t.p("自分の判断　" + ACTIONS[row["action"]])
                    t.p(row["detail"], classes="chat-text")
                    t.small(local_time(row["at"]))
            if not any(row.get("final", True) for row in reviews) and all(
                row.get("awaiting_confirmation") for row in answered
            ):
                t.p("完了したタスクはありません。", classes="muted")
    intermediates = [row for row in reviews if not row.get("final", True)]
    if intermediates:
        with t.section(aria_label="途中段階の判断履歴"):
            t.h2("途中段階の判断履歴")
            for row in intermediates:
                t.p(f"{row['name']} ／ 段階承認 ／ {row['detail']} ／ {local_time(row['at'])}")
    if "history" in board:
        pager("問い合わせ", "history", board["history"])
    else:
        pager("未回答の問い合わせ", "open", board["unanswered"])
        pager("回答済みの問い合わせ", "answered", board["answered"])
    pager("自分の判断履歴", "review", board["reviews"])
    btn("再読み込み", load, intent="view")
