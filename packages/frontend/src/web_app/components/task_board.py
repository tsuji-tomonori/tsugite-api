"""承認依頼と問い合わせを担当状態ごとのカードで表示する。"""

from collections.abc import Awaitable, Callable
from typing import Any

from actions.inquiries import reply_inquiry
from actions.listing_data import review_publication
from actions.requests import decide
from actions.task_board import board_page, process_card
from content.access_log_display import local_time
from content.input_rules import input_rule
from content.portal_labels import ACTIONS, LABEL
from js import document
from puepy import t
from routing.portal_navigation import load
from runtime.portal_ui import action, ctx

from components.controls import btn, field
from components.product_views import publication_status, review_node_field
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
        classes="btn btn-primary task-submit",
        on_click=action(process_card, ctx["board"], fn, *args),
    )


def review_card(row: dict[str, Any], publication: bool) -> None:
    """種別、対象、現在の段階と判断に必要な入力を表示する。"""
    key = row["id"]
    kind = "公開承認依頼" if publication else "利用承認依頼"
    prefix = "publication-" if publication else "access-"
    with t.article(
        classes="task-card",
        id=prefix + key,
        draggable="true",
        on_dragstart=drag_start,
        on_dragend=drag_end,
    ):
        t.span(kind, classes="task-kind")
        t.h3(row["name"] if publication else row["asset_name"])
        review_node_field(row, publication)
        if publication:
            t.p(publication_status(row))
            t.a("申請の詳細", href="#/api/" + key)
            field(
                "判断理由",
                "publication-reason-" + key,
                required=input_rule("publication-reason"),
            )
            with t.div(classes="btn-grouping"):
                submit("この段階を承認", review_publication, row, True, "publication-reason-" + key)
                btn(
                    "却下",
                    process_card,
                    ctx["board"],
                    review_publication,
                    row,
                    False,
                    "publication-reason-" + key,
                    danger=True,
                )
        else:
            t.p(row["project"] + " · " + LABEL[row["environment"]])
            request_status(row)
            t.p(row["reason"], classes="chat-text")
            t.a("申請の詳細", href="#/inbox")
            field(
                "判断理由",
                "reason-" + key,
                required=input_rule("decision-reason"),
            )
            with t.div(classes="btn-grouping"):
                submit("この段階を承認", decide, row, "approve")
                btn("却下", process_card, ctx["board"], decide, row, "reject", danger=True)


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
        if actionable:
            field(
                "回答",
                "reply-" + key,
                textarea=True,
                required=input_rule("inquiry-reply"),
            )
            submit("回答を送信", reply_inquiry, key)
        elif row["answer"]:
            t.p("回答済み")
            t.p(row["answer"], classes="chat-text")
        else:
            t.p("運営の回答待ち")


def pager(label: str, source: str, rows: list[dict[str, Any]]) -> None:
    """問い合わせと判断履歴を個別にページ移動する。"""
    offset = ctx["board"]["offsets"].get(source, 0)
    if offset or len(rows) > 20:
        with t.nav(aria_label=label, classes="btn-grouping"):
            t.span(f"{label}　{offset // 20 + 1}ページ")
            if offset:
                btn("前へ", board_page, source, offset - 20)
            if len(rows) > 20:
                btn("次へ", board_page, source, offset + 20)


def task_board() -> None:
    """受信タスクと自分の判断履歴を業務上の状態に沿って並べる。"""
    t.a("通知一覧に戻る", href="#/notifications")
    board = ctx.get("board")
    if board is None:
        btn("再読み込み", load)
        return
    admin = ctx["me"]["admin"]
    unanswered = board["unanswered"][:20]
    answered = board["answered"][:20]
    reviews = board["reviews"][:20]
    t.p("判断理由または回答を入力し、カードを完了列へ移動するか、カード内のボタンで確定します。")
    with t.div(classes="task-board"):
        with t.section(aria_label="要対応", classes="task-lane"):
            pending = len(board["publications"]) + len(board["grants"])
            t.h2("要対応")
            if "history" in board:
                pending += len(unanswered) if admin else 0
                t.p(f"このページの対応待ち {pending}件")
            else:
                offset = board["offsets"].get("open", 0)
                pending += offset + len(board["unanswered"]) if admin else 0
                suffix = "以上" if admin and len(board["unanswered"]) > 20 else ""
                t.p(f"自分の対応待ち {pending}件{suffix}")
            for row in board["publications"]:
                review_card(row, True)
            for row in board["grants"]:
                review_card(row, False)
            if admin:
                for row in unanswered:
                    inquiry_card(row, True)
            if not (board["publications"] or board["grants"] or admin and unanswered):
                t.p("要対応のタスクはありません。", classes="muted")
        if not admin:
            with t.section(aria_label="回答待ち", classes="task-lane"):
                t.h2("回答待ち")
                for row in unanswered:
                    inquiry_card(row, False)
                if not unanswered:
                    t.p("回答待ちの問い合わせはありません。", classes="muted")
        with t.section(
            aria_label="完了", classes="task-lane task-done", on_dragover=drag_over, on_drop=drop_task
        ):
            t.h2("完了")
            for row in answered:
                inquiry_card(row, False)
            for row in reviews:
                with t.article(classes="task-card"):
                    publication = row["action"].startswith("publication.")
                    t.span("公開承認依頼" if publication else "利用承認依頼", classes="task-kind")
                    t.h3(row["name"])
                    t.p(row["project"] + " · " + LABEL.get(row["environment"], "公開"))
                    t.p("自分の判断　" + ACTIONS[row["action"]])
                    t.p(row["detail"], classes="chat-text")
                    t.small(local_time(row["at"]))
            if not (reviews or answered):
                t.p("完了したタスクはありません。", classes="muted")
    if "history" in board:
        pager("問い合わせ", "history", board["history"])
    else:
        pager("未回答の問い合わせ", "open", board["unanswered"])
        pager("回答済みの問い合わせ", "answered", board["answered"])
    pager("自分の判断履歴", "review", board["reviews"])
    btn("再読み込み", load)
