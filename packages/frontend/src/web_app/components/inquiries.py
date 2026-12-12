"""問い合わせの履歴と返信欄を表示する。"""

from __future__ import annotations

from actions.inquiries import change_scope, inquiry_page, reply_inquiry
from actions.task_board import task_path
from content.input_rules import input_rule
from puepy import t
from runtime.portal_ui import action, ctx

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
    entries = ctx.get("inquiries", [])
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
                    t.td(record["question"], classes="chat-text")
                    with t.td():
                        if record["answer"]:
                            if not admin_view:
                                t.strong(
                                    "利用者確認待ち" if record.get("awaiting_confirmation") else "完了"
                                )
                            t.div(record["answer"], classes="chat-text")
                        elif admin_view:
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
    offset = ctx.get("inquiry_offset", 0)
    pagination(
        "問い合わせのページ",
        offset // 20 + 1,
        page_limit(offset, 20, len(entries) > 20, getattr(entries, "total", None)),
        lambda n: inquiry_page(admin_view, (n - 1) * 20),
    )
