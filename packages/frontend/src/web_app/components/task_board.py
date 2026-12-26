"""タスクを状態別に並べ、選んだ一件の詳細を開く。"""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from actions.task_board import (
    board_page,
    change_review_scope,
    copy_task,
    fetch_board,
    open_ticket,
    show_lane,
    task_path,
)
from content.button_style import button_classes
from content.portal_labels import ACTIONS, LABEL
from puepy import t
from routing.portal_navigation import load
from runtime.portal_ui import action, ctx

from components.catalog import asset_icon
from components.controls import btn, field, link
from components.page_heading import page_heading
from components.pagination import page_limit, pagination
from components.task_detail import history_detail, inquiry_detail, review_detail, review_kind
from components.work_tabs import task_tabs


def ticket(
    key: str,
    kind: str,
    summary: str,
    detail: Callable[..., None],
    *args: Any,
    path: str = "#/tasks",
    context: str = "",
    status: str = "",
) -> None:
    """種別と概要をひとつのボタンにまとめ、キーボードでも詳細を開けるようにする。"""
    board = ctx.get("board") or {}
    paired = bool(board.get("selected"))
    selected = (board.get("anchor") or ("",))[0] if paired else ""
    card_id = "task-card-" + key if paired else key
    with t.article(classes="task-card", id=card_id):
        with t.button(
            type="button",
            classes="task-ticket",
            id="ticket-" + key,
            on_click=action(open_ticket, key, path, summary, detail, *args),
            **({"aria_current": "page"} if selected == key else {}),
        ):
            if kind == "問い合わせ":
                t.span("", classes="product-symbol", data_icon="chat", aria_hidden="true")
            else:
                asset_icon(summary)
            t.span(kind, classes="task-kind")
            if context:
                t.small(context, classes="task-context")
            t.span(summary, classes="task-summary")
            if status:
                t.small(status, classes="task-owner")


def review_owner(stage: dict[str, Any]) -> str:
    """審査段階と現在の担当を、一覧で識別できる短い表示にする。"""
    if not stage:
        return ""
    viewer = ctx["me"].get("subject")
    if viewer and (stage.get("subject") == viewer or stage.get("reviewer") == "person/" + viewer):
        owner = "自分の担当"
    elif stage.get("subject"):
        owner = stage.get("label") or "担当者あり"
    elif stage.get("project"):
        owner = "未割当"
    else:
        owner = "審査待ち"
    return f"第{stage['node'] + 1}段階 · {owner}"


def received(at: str | None) -> str:
    """受付からの経過を短く表示し、古い記録に日時がない場合は省略する。"""
    if not at:
        return ""
    start = datetime.fromisoformat(at)
    start = start.replace(tzinfo=start.tzinfo or UTC)
    minutes = max(0, int((datetime.now(UTC) - start).total_seconds() // 60))
    if minutes >= 1440:
        return f"{minutes // 1440}日前"
    return f"{minutes // 60}時間前" if minutes >= 60 else f"{minutes}分前"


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
        context=received(row.get("at")),
    )


def pager(label: str, source: str, rows: list[dict[str, Any]]) -> None:
    """問い合わせと判断履歴を個別にページ移動する。"""
    offset = ctx["board"]["offsets"].get(source, 0)
    if offset or len(rows) > 20:
        current = offset // 20 + 1
        total = ctx["board"].get(source + "_count", getattr(rows, "total", None))
        pagination(
            label,
            current,
            page_limit(offset, 20, len(rows) > 20, total),
            lambda n: board_page(source, (n - 1) * 20),
            status=f"{label}　{current}ページ",
        )


def board_tabs(board: dict[str, Any]) -> None:
    """一覧でも選択中の詳細でも、同じ絞り込みを現在位置として示す。"""
    path = {"完了": "tasks?lane=completed", "判断履歴": "tasks?lane=reviews"}
    task_tabs(path.get(board.get("lane", ""), "tasks"))


def task_detail_page() -> None:
    """共有リンクまたは一覧から開いた一件のタスクを描画する。"""
    board = ctx.get("board") or {}
    if board.get("selected") and board.get("anchor") and board.get("share_path") != "#/tasks":
        board_tabs(board)
        with t.div(classes="paired-layout task-detail-layout"):
            with t.section(classes="paired-list", aria_label="タスクボードの一覧"):
                board_list(board, paired=True)
            task_detail_body(board)
    else:
        task_detail_body(board)


def task_detail_body(board: dict[str, Any]) -> None:
    """選択中のタスクまたは現在の権限で取得した共有タスクだけを描画する。"""
    with t.section(classes="task-detail", aria_label="タスク詳細"):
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
        detail(*args)
        path = board.get("share_path", "#/tasks")
        if path != "#/tasks":
            with t.div(classes="task-sharing"):
                t.small("タスクキー　" + path.removeprefix("#/tasks/").partition("/")[0])
                btn("タスクキー・件名・リンクをコピー", copy_task, path, summary, intent="view")


def task_board() -> None:
    """受信タスクと自分の判断履歴を業務上の状態に沿って並べる。"""
    board = ctx.get("board")
    page_heading("タスク詳細" if board and board.get("selected") else "タスクボード")
    if not (board and board.get("selected")):
        board_tabs(board or {})
    if (ctx.get("me") or {}).get("admin"):
        with t.div(classes="publication-route-entry"):
            link("公開条件・承認経路を編集", "inbox?settings=publication", button=True)
    if board is None:
        btn("再読み込み", load, intent="view")
        return
    if board.get("selected"):
        task_detail_page()
        return
    board_list(board)


def completion_counts(
    board: dict[str, Any], counts: dict[str, int], scope: str, *, paired: bool
) -> None:
    """選択中の完了詳細に添える一覧件数を、元の絞り込みの範囲で表示する。"""
    if paired and board.get("selected") and board["selected"] is board.get("confirmed_selection"):
        with t.div(aria_label="このページの件数", role="group", classes="task-completion-counts"):
            t.small(f"要対応 {counts['要対応']}件")
            if counts["担当中"]:
                t.small(f"担当中 {counts['担当中']}件")
            if scope != "actionable":
                t.small(f"完了 {counts['完了']}件")


def review_ticket(
    row: dict[str, Any], publication: bool, stage: dict[str, Any], names: dict[str, str]
) -> None:
    """種別ごとの審査カードへ申請元・担当・受付の情報を表示する。"""
    kind = "publication" if publication else "access"
    if publication:
        owner = row.get("owner")
        environments = "・".join(LABEL.get(env, env) for env in row.get("environments", ()))
        scope = f"提供元 {names.get(owner, owner)}" if owner else ""
        if environments:
            scope += (" ／ " if scope else "") + "設定環境 " + environments
    else:
        scope = f"申請元 {names.get(row['project'], row['project'])} ／ {LABEL[row['environment']]}"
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
        status=review_owner(stage),
        context=" ／ ".join(
            filter(
                None,
                (
                    scope,
                    f"申請者 {row['applicant']}" if row.get("applicant") else "",
                    received(row.get("submitted_at") or row.get("application", {}).get("submitted_at")),
                ),
            )
        ),
    )


def board_toolbar(
    board: dict[str, Any],
    scope: str,
    projects: list[str],
    names: dict[str, str],
    counts: dict[str, int],
    lane: str,
) -> None:
    """一覧にだけ表示する操作・審査対象・状態件数を配置する。"""
    with t.div(classes="task-toolbar"):
        field(
            "審査タスクの表示",
            "review-scope",
            options=[
                ("all", "すべての宛先"),
                ("mine", "自分の担当"),
                ("actionable", "自分が対応できるタスク"),
                *[("project/" + key, names.get(key, key)) for key in projects],
            ],
            text=scope,
            on_change=action(change_review_scope),
        )
        with t.div(classes="btn-grouping"):
            if ctx.get("task_from_notifications"):
                t.a("通知一覧に戻る", href="#/notifications")
            btn("再読み込み", fetch_board, board["offsets"], intent="view")
            if (ctx.get("me") or {}).get("owners"):
                link(
                    "提供元への問い合わせ：自分の担当のみ",
                    "provider-inquiries?scope=assigned",
                    button=True,
                )
    t.p("状態で絞り込み（このページの件数）", id="task-filter-label", classes="task-filter-label")
    with t.div(role="group", aria_labelledby="task-filter-label", classes="task-filters"):
        for label in ("すべて", *counts):
            with t.button(
                type="button",
                id="task-filter-" + label,
                classes=button_classes("view") + " task-filter",
                aria_pressed=str(lane == label).lower(),
                on_click=action(show_lane, label),
            ):
                t.span(label)
                if label in counts:
                    t.span(str(counts[label]) + "件", classes="task-count")


def history_ticket(index: int, row: dict[str, Any]) -> None:
    """途中判断と最終判断を区別し、元の申請と対応する履歴を開く。"""
    prefix = "review" if row.get("final", True) else "step"
    ticket(
        f"{prefix}-{row.get('id', index)}",
        review_kind(row["action"].startswith("publication.")),
        row["name"],
        history_detail,
        row,
        status=ACTIONS.get(row["action"], "判断済み"),
        path=task_path("REV-" + row["id"]) if row.get("id") else "#/tasks",
    )


def board_list(board: dict[str, Any], *, paired: bool = False) -> None:
    """同じページ・表示条件のカードを、専用一覧または詳細の横に表示する。"""
    admin = ctx["me"]["admin"]
    unanswered = board["unanswered"][:20]
    legacy = board.get("answered", [])[:20]
    awaiting = board.get("awaiting", [row for row in legacy if row.get("awaiting_confirmation")])
    completed = board.get("completed", [row for row in legacy if not row.get("awaiting_confirmation")])
    reviews = board["reviews"][:20]
    if board.get("lane") == "判断履歴":
        with t.section(classes="task-lane", aria_label="自分の判断履歴"):
            t.h2("自分の判断履歴")
            for index, row in enumerate(reviews):
                history_ticket(index, row)
            if not reviews:
                t.p("このページに判断履歴はありません。", classes="task-empty")
            pager("自分の判断履歴", "review", board["reviews"])
        return
    tasks = [
        (row, publication, stage)
        for publication, source in ((True, "publications"), (False, "grants"))
        for row in board[source]
        for stage in (row.get("tasks") or [{}])
    ]
    scope = board.get("scope", "all")
    projects = sorted({stage["project"] for _, _, stage in tasks if stage.get("project")})
    names = ctx["me"].get("known_project_labels", {})
    if scope not in {"all", "mine", "actionable"} and scope.removeprefix("project/") not in projects:
        scope = "all"
    if scope == "mine":
        viewer = ctx["me"].get("subject", "")
        tasks = [
            card
            for card in tasks
            if card[2].get("subject") == viewer or card[2].get("reviewer") == "person/" + viewer
        ]
    elif scope == "actionable":
        viewer = ctx["me"].get("subject", "")
        tasks = [card for card in tasks if not card[2].get("subject") or card[2]["subject"] == viewer]
        unanswered = unanswered if admin else []
        awaiting = [row for row in awaiting if row.get("own")]
        completed, reviews = [], []
    elif scope.startswith("project/"):
        tasks = [card for card in tasks if card[2].get("project") == scope.removeprefix("project/")]
    pending = [card for card in tasks if not card[2].get("subject")]
    assigned = [card for card in tasks if card[2].get("subject")]
    finals = [row for row in reviews if row.get("final", True)]
    intermediates = [row for row in reviews if not row.get("final", True)]
    provider_cards = [
        row
        for row in board.get("provider_inquiries", [])[:20]
        if scope == "actionable" and row["status"] == "回答待ち"
    ]
    counts = {
        "要対応": len(pending) + (len(unanswered) if admin else 0),
        "担当中": len(assigned) + len(provider_cards),
    }
    if not admin:
        counts["回答待ち"] = len(unanswered)
    counts["利用者確認待ち"] = len(awaiting[:20])
    counts["完了"] = len(completed[:20]) + len(finals)
    lane = board.get("lane", "すべて")
    if not paired:
        board_toolbar(board, scope, projects, names, counts, lane)

    completion_counts(board, counts, scope, paired=paired)

    def visible_lane(title: str) -> bool:
        return lane == title or (lane == "すべて" and counts[title] > 0)

    if lane == "すべて" and not any(counts.values()):
        t.p("このページにタスクはありません。", classes="task-empty")
    with t.div(classes="task-board"):
        for title, cards, incoming in (
            ("要対応", pending, unanswered if admin else []),
            ("担当中", assigned, []),
        ):
            if not visible_lane(title):
                continue
            with t.section(aria_label=title, classes="task-lane", data_lane=title):
                t.h2(title)
                shared = provider_cards if title == "担当中" else []
                if not cards and not incoming and not shared:
                    t.p(f"{title}のタスクはありません。", classes="task-empty")
                for inquiry in shared:
                    with t.article(classes="box", aria_label="提供元宛ての担当問い合わせ"):
                        t.p(inquiry["asset_name"])
                        link(
                            inquiry["title"],
                            "provider-inquiries?scope=assigned&offset=0&selected="
                            + inquiry["inquiry_id"],
                        )
                        t.small("回答待ち")
                for row, publication, stage in cards:
                    review_ticket(row, publication, stage, names)
                for row in incoming:
                    inquiry_ticket(row, True)
        if not admin and visible_lane("回答待ち"):
            with t.section(aria_label="回答待ち", classes="task-lane", data_lane="回答待ち"):
                t.h2("回答待ち")
                for row in unanswered:
                    inquiry_ticket(row, False)
                if not unanswered:
                    t.p("回答待ちの問い合わせはありません。", classes="task-empty")
        if visible_lane("利用者確認待ち"):
            with t.section(aria_label="利用者確認待ち", classes="task-lane", data_lane="利用者確認待ち"):
                t.h2("利用者確認待ち")
                t.p("問い合わせた本人が回答を確認すると完了します。")
                if "awaiting_count" in board:
                    t.p(f"確認待ち {board['awaiting_count']}件")
                for row in awaiting[:20]:
                    inquiry_ticket(row, False)
                if not paired:
                    pager("確認待ちの問い合わせ", "awaiting", awaiting)
        if visible_lane("完了"):
            with t.section(aria_label="完了", classes="task-lane", data_lane="完了"):
                t.h2("完了")
                for row in completed[:20]:
                    inquiry_ticket(row, False)
                if not paired:
                    pager("完了した問い合わせ", "completed", completed)
                for index, row in enumerate(finals):
                    history_ticket(index, row)
                if not finals and not completed:
                    t.p("完了したタスクはありません。", classes="task-empty")
    if lane == "すべて" and intermediates:
        with t.section(aria_label="途中段階の判断履歴"):
            t.h2("途中段階の判断履歴")
            for index, row in enumerate(intermediates):
                history_ticket(index, row)
    if "history" in board:
        if lane != "担当中":
            pager("問い合わせ", "history", board["history"])
    else:
        if lane in ("すべて", "要対応" if admin else "回答待ち"):
            pager("未回答の問い合わせ", "open", board["unanswered"])
        if "answered" in board and lane in ("すべて", "利用者確認待ち", "完了"):
            pager("回答済みの問い合わせ", "answered", board["answered"])
    if lane in ("すべて", "完了"):
        pager("自分の判断履歴", "review", board["reviews"])
