"""タスクを状態別に並べ、選んだ一件の詳細を開く。"""

from collections.abc import Callable
from typing import Any

from actions.task_board import (
    board_page,
    change_review_scope,
    copy_task,
    open_ticket,
    select_task,
    task_path,
)
from content.portal_labels import LABEL
from puepy import t
from routing.portal_navigation import load
from runtime.portal_ui import action, ctx

from components.controls import btn, field
from components.page_heading import page_heading
from components.task_detail import history_detail, inquiry_detail, review_detail, review_kind


def ticket(
    key: str,
    kind: str,
    summary: str,
    detail: Callable[..., None],
    *args: Any,
    path: str = "#/tasks",
    context: str = "",
) -> None:
    """種別と概要をひとつのボタンにまとめ、キーボードでも詳細を開けるようにする。"""
    with t.article(classes="task-card", id=key):
        with t.button(
            type="button",
            classes="task-ticket",
            id="ticket-" + key,
            on_click=action(open_ticket, key, path, summary, detail, *args),
        ):
            t.span(kind, classes="task-kind")
            if context:
                t.small(context, classes="task-context")
            t.span(summary, classes="task-summary")


def inquiry_ticket(row: dict[str, Any], actionable: bool) -> None:
    """受付番号に対応する質問の概要を表示する。"""
    ticket(
        "inquiry-" + row["inquiry_id"],
        "問い合わせ",
        row["question"],
        inquiry_detail,
        row,
        actionable,
        path=task_path("INQ-" + row["inquiry_id"]),
    )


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


def task_detail_page() -> None:
    """共有リンクまたは一覧から開いた一件のタスクを描画する。"""
    board = ctx.get("board") or {}
    with t.section(classes="task-detail", aria_label="タスク詳細"):
        if "anchor" in board or "selected" in board:
            btn("タスクボードに戻る", select_task, intent="view")
        else:
            t.a("タスクボードに戻る", href="#/tasks")
        detail: Callable[..., None]
        args: tuple[Any, ...]
        if remote := board.get("remote_task"):
            key, row = remote
            if "inquiry_id" in row:
                summary = row["question"]
                detail, args = inquiry_detail, (row, ctx["me"]["admin"] and row["answer"] is None)
            elif "action" in row:
                summary = row["name"]
                detail, args = history_detail, (row,)
            else:
                publication = "asset_name" not in row
                summary = row["name"] if publication else row["asset_name"]
                stage = next(s for s in row["tasks"] if "REV-" + s["task_id"] == key)
                detail, args = review_detail, (row, publication, stage)
        elif selected := board.get("selected"):
            detail, args = selected
            summary = board.get("summary", "")
        else:
            t.p("タスクが見つからないか、閲覧権限がありません。")
            return
        path = board.get("share_path", "#/tasks")
        if path != "#/tasks":
            t.small("タスクキー　" + path.removeprefix("#/tasks/").partition("/")[0])
            btn("タスクキー・件名・リンクをコピー", copy_task, path, summary, intent="view")
        detail(*args)


def task_board() -> None:
    """受信タスクと自分の判断履歴を業務上の状態に沿って並べる。"""
    board = ctx.get("board")
    page_heading("タスク詳細" if board and board.get("selected") else "タスクボード")
    if board is None:
        btn("再読み込み", load, intent="view")
        return
    if board.get("selected"):
        task_detail_page()
        return
    t.a("通知一覧に戻る", href="#/notifications")
    admin = ctx["me"]["admin"]
    unanswered = board["unanswered"][:20]
    legacy = board.get("answered", [])[:20]
    awaiting = board.get("awaiting", [row for row in legacy if row.get("awaiting_confirmation")])
    completed = board.get("completed", [row for row in legacy if not row.get("awaiting_confirmation")])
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
    with t.div(classes="task-board"):
        for title, assigned in (("要対応", False), ("担当中", True)):
            with t.section(aria_label=title, classes="task-lane"):
                t.h2(title)
                cards = [card for card in tasks if bool(card[2].get("subject")) == assigned]
                incoming = unanswered if admin and not assigned else []
                t.p(f"このページのタスク {len(cards) + len(incoming)}件")
                for row, publication, stage in cards:
                    kind = "publication" if publication else "access"
                    ticket(
                        f"{kind}-{row['id']}-{stage.get('node', 0)}",
                        review_kind(publication),
                        row["name"] if publication else row["asset_name"],
                        review_detail,
                        row,
                        publication,
                        stage,
                        path=task_path("REV-" + stage["task_id"], kind + "/" + row["id"])
                        if stage.get("task_id")
                        else "#/tasks",
                        context=(
                            f"受付番号 {row['id'][:8]}"
                            if publication
                            else f"申請元 {names.get(row['project'], row['project'])} ／ "
                            f"{LABEL[row['environment']]} ／ 受付番号 {row['id'][:8]}"
                        ),
                    )
                for row in incoming:
                    inquiry_ticket(row, True)
        if not admin:
            with t.section(aria_label="回答待ち", classes="task-lane"):
                t.h2("回答待ち")
                for row in unanswered:
                    inquiry_ticket(row, False)
                if not unanswered:
                    t.p("回答待ちの問い合わせはありません。", classes="muted")
        with t.section(aria_label="利用者確認待ち", classes="task-lane"):
            t.h2("利用者確認待ち")
            t.p("問い合わせた本人が回答を確認すると完了します。")
            if "awaiting_count" in board:
                t.p(f"確認待ち {board['awaiting_count']}件")
            for row in awaiting[:20]:
                inquiry_ticket(row, False)
            pager("確認待ちの問い合わせ", "awaiting", awaiting)
        with t.section(aria_label="完了", classes="task-lane task-done"):
            t.h2("完了")
            t.p("最終承認・却下した申請と、確認が終わった問い合わせです。")
            for row in completed[:20]:
                inquiry_ticket(row, False)
            pager("完了した問い合わせ", "completed", completed)
            for index, row in enumerate(reviews):
                if row.get("final", True):
                    ticket(
                        f"review-{row.get('id', index)}",
                        review_kind(row["action"].startswith("publication.")),
                        row["name"],
                        history_detail,
                        row,
                        path=task_path("REV-" + row["id"]) if row.get("id") else "#/tasks",
                    )
            if not any(row.get("final", True) for row in reviews) and not completed:
                t.p("完了したタスクはありません。", classes="muted")
    intermediates = [row for row in reviews if not row.get("final", True)]
    if intermediates:
        with t.section(aria_label="途中段階の判断履歴"):
            t.h2("途中段階の判断履歴")
            for index, row in enumerate(intermediates):
                ticket(
                    f"step-{row.get('id', index)}",
                    review_kind(row["action"].startswith("publication.")),
                    row["name"],
                    history_detail,
                    row,
                    path=task_path("REV-" + row["id"]) if row.get("id") else "#/tasks",
                )
    if "history" in board:
        pager("問い合わせ", "history", board["history"])
    else:
        pager("未回答の問い合わせ", "open", board["unanswered"])
        if "answered" in board:
            pager("回答済みの問い合わせ", "answered", board["answered"])
    pager("自分の判断履歴", "review", board["reviews"])
    btn("再読み込み", load, intent="view")
