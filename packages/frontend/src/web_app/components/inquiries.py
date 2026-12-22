"""問い合わせの履歴と返信欄を表示する。"""

from __future__ import annotations

from typing import Any

from actions.inquiries import (
    change_scope,
    inquiry_page,
    own_inquiry_row,
    reply_inquiry,
    return_to_own_inquiries,
    show_own_inquiry,
    visible_inquiry_rows,
)
from actions.task_board import task_path
from content.input_rules import input_rule
from puepy import t
from runtime.portal_ui import action, ctx, route_params

from components.controls import btn, link
from components.list_layout import disclosure, result_table
from components.pagination import page_limit, pagination


def inquiries() -> None:
    """受付履歴と権限に応じた回答欄を描画する。"""
    admin_view = ctx.get("inquiry_incoming", False)
    if not admin_view and (receipt := ctx.get("inquiry_receipt")):
        t.p("問い合わせを受け付けました。受付番号 " + receipt, role="status")
    with t.div(classes="list-tools"):
        if ctx["me"]["admin"]:
            with t.select(
                id="inquiry-scope",
                aria_label="問い合わせの表示対象",
                classes="form-select",
                on_change=action(change_scope),
                required=input_rule("inquiry-scope"),
            ):
                t.option("自分の分", value="mine", selected=not admin_view)
                t.option("運営あて", value="incoming", selected=admin_view)
        if not admin_view:
            link("新しい問い合わせ", "inquiries/create", button=True)
    entries = visible_inquiry_rows()
    if entries is None:
        return
    offset = ctx.get("inquiry_offset", 0)
    args = route_params()
    selected = args.get("selected", "")
    detail = own_inquiry_row(selected) if args.get("scope") == "mine" else None
    if detail is None:
        inquiry_list(entries, offset, admin_view)
        return
    with t.div(classes="own-inquiry-pair"):
        with t.div(classes="own-inquiry-list"):
            inquiry_list(entries, offset, admin_view, selected)
        own_detail(detail, offset)


def own_detail(row: dict[str, Any], offset: int) -> None:
    """現在ページの本人の受付と回答を表示する。"""
    key = row["inquiry_id"]
    with t.section(classes="box own-inquiry-detail", aria_labelledby="own-inquiry-detail"):
        t.h2("問い合わせの詳細", id="own-inquiry-detail", tabindex="-1")
        t.p("受付番号 " + key)
        t.h3("問い合わせ内容")
        t.p(row["question"], classes="chat-text")
        t.h3("回答")
        if row["answer"] is None:
            t.p("回答待ち")
        else:
            t.p("利用者確認待ち" if row.get("awaiting_confirmation") else "完了")
            t.p(row["answer"], classes="chat-text")
        link("タスク詳細を開く", task_path("INQ-" + key).removeprefix("#/"), button=True)
        btn("問い合わせ一覧に戻る", return_to_own_inquiries, offset, key, intent="view")


def inquiry_list(
    entries: list[dict[str, Any]], offset: int, admin_view: bool, selected: str = ""
) -> None:
    """既存の一覧、タスクリンク、運営の回答操作を表示する。"""
    if not entries:
        t.p("問い合わせはありません。", classes="empty")
    else:
        with result_table(
            "運営への問い合わせ" if admin_view else "自分の問い合わせ",
            ("受付番号", "問い合わせ内容", "回答"),
        ):
            for record in entries[:20]:
                key = record["inquiry_id"]
                with t.tr():
                    if admin_view:
                        t.th(key, scope="row", classes="mono")
                    else:
                        with t.th(scope="row", classes="mono", aria_label=key):
                            t.a(
                                key,
                                href=task_path("INQ-" + key),
                                aria_label="問い合わせの詳細・受付番号 " + key,
                            )
                    with t.td(classes="chat-text"):
                        t.span(record["question"])
                        if not admin_view and record.get("own"):
                            t.button(
                                "一覧内で表示",
                                id="own-inquiry-select-" + key,
                                type="button",
                                aria_label="一覧内で表示・受付番号 " + key,
                                on_click=action(show_own_inquiry, offset, key),
                                **({"aria_current": "true"} if key == selected else {}),
                            )
                    with t.td():
                        if record["answer"] is not None:
                            t.strong("利用者確認待ち" if record.get("awaiting_confirmation") else "完了")
                            t.div(record["answer"], classes="chat-text")
                        elif admin_view:
                            t.strong("未回答")
                            with disclosure("回答する"):
                                with t.label(classes="field"):
                                    t.span("回答")
                                    t.textarea(
                                        id="reply-" + key,
                                        classes="form-control",
                                        minlength=2,
                                        maxlength=2000,
                                        required=input_rule("inquiry-reply"),
                                    )
                                btn("回答を送信", reply_inquiry, key, intent="execute")
                        else:
                            t.span("回答待ち", classes="muted")
    pagination(
        "問い合わせのページ",
        offset // 20 + 1,
        page_limit(offset, 20, len(entries) > 20, getattr(entries, "total", None)),
        lambda n: inquiry_page(admin_view, (n - 1) * 20),
    )
