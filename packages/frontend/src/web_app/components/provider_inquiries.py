"""提供元への問い合わせ作成・一覧・担当回答を表示する。"""

from typing import Any

from actions import provider_inquiries as inquiry_actions
from content.input_rules import input_rule
from puepy import t
from runtime.portal_ui import ctx

from components.controls import btn, link
from components.work_tabs import page_links


def provider_inquiry_create() -> None:
    """提供元を示し、送信前に明示した共有だけを受け付ける。"""
    form = ctx.get("provider_inquiry_form")
    if not form or form["identity"] != inquiry_actions.view_identity():
        t.p("提供元を確認できませんでした。")
        return
    a = form["asset"]
    link("対象APIに戻る", "api/" + a["id"])
    t.p("対象API：" + a["name"])
    t.p("送信先：" + a["owner"] + " の割当担当者")

    def keep_title(event: Any) -> None:
        form["title"] = str(event.target.value)

    def keep_question(event: Any) -> None:
        form["question"] = str(event.target.value)

    def keep_consent(event: Any) -> None:
        form["consent"] = bool(event.target.checked)

    with t.label(classes="field"):
        t.span("件名（必須）")
        t.input(
            id="provider-inquiry-title",
            type="text",
            classes="form-control",
            required=input_rule("provider-inquiry-title"),
            maxlength=120,
            value=form.get("title", ""),
            on_input=keep_title,
        )
    with t.label(classes="field"):
        t.span("問い合わせ内容（必須）")
        t.textarea(
            form.get("question", ""),
            id="provider-inquiry-question",
            classes="form-control",
            required=input_rule("provider-inquiry-question"),
            maxlength=2000,
            on_input=keep_question,
        )
    with t.label(classes="field"):
        t.input(
            id="provider-inquiry-consent",
            type="checkbox",
            required=input_rule("provider-inquiry-consent"),
            checked=form.get("consent", False),
            on_change=keep_consent,
        )
        t.span("この提供元の割当担当者に件名と本文を共有する")
    btn("提供元に送信", inquiry_actions.send_provider_inquiry, intent="execute")


def provider_inquiry_panel(snapshot: dict[str, Any]) -> None:
    """管理者の割当と、本文を読む権限を持つ当事者の画面を分ける。"""
    row = snapshot["selected"]
    key = row["inquiry_id"]
    with t.section(classes="box", aria_label="提供元への問い合わせの詳細"):
        t.h2("受付番号 " + key)
        t.p(row["asset_name"])
        t.p(row["status"])
        if snapshot["scope"] == "triage":
            with t.label(classes="field"):
                t.span("担当者")
                with t.select(
                    id="provider-inquiry-assignee",
                    classes="form-select",
                    aria_label="担当者",
                    required=input_rule("provider-inquiry-assignee"),
                ):
                    t.option("担当者を選んでください", value="")
                    t.option("割当解除", value="#clear")
                    for person in snapshot["candidates"]:
                        t.option(person["label"], value=person["subject"])
            btn(
                "担当を保存",
                inquiry_actions.update_inquiry,
                "assignment",
                key,
                row["revision"],
                intent="execute",
            )
            return
        if not (record := snapshot["record"]):
            t.p("閲覧できる担当ではなくなりました。")
            return
        t.h3(record["title"])
        t.p(record["question"], classes="chat-text")
        if record["answer"]:
            t.p(record["answer"], classes="chat-text")
            if record["own"] and record["status"] == "利用者確認待ち":
                btn(
                    "回答を確認して完了",
                    inquiry_actions.update_inquiry,
                    "confirmation",
                    key,
                    row["revision"],
                    intent="execute",
                )
        elif snapshot["scope"] == "assigned":
            with t.label(classes="field"):
                t.span("回答（必須）")
                t.textarea(
                    id="provider-inquiry-answer",
                    classes="form-control",
                    maxlength=2000,
                    required=input_rule("provider-inquiry-answer"),
                )
            btn(
                "回答を送信",
                inquiry_actions.update_inquiry,
                "reply",
                key,
                row["revision"],
                intent="execute",
            )


def provider_inquiries() -> None:
    """現在の受付・明示担当・割当管理の入口を分けて表示する。"""
    snapshot = inquiry_actions.current_snapshot()
    me = ctx.get("me") or {}
    scopes = [
        (inquiry_actions.destination(key), label)
        for key, label in inquiry_actions.SCOPES.items()
        if key == "mine"
        or (key == "triage" and me.get("admin"))
        or (key == "assigned" and me.get("owners"))
    ]
    if len(scopes) > 1:
        current = inquiry_actions.destination(snapshot["scope"] if snapshot else "mine")
        with t.div(classes="inquiry-tools"):
            page_links("提供元への問い合わせの表示", current, scopes)
    if not snapshot:
        return
    rows = snapshot["rows"]
    scope, offset = snapshot["scope"], snapshot["offset"]
    with t.section(classes="box", aria_label=inquiry_actions.SCOPES[scope]):
        for row in rows[:20]:
            label = row["title"] or row["asset_name"]
            with t.a(
                href="#/" + inquiry_actions.destination(scope, offset, row["inquiry_id"]),
                classes="provider-inquiry-row",
                aria_label=label,
                aria_current="true" if row == snapshot["selected"] else "false",
            ):
                t.span(label)
                t.small(row["status"], classes="muted")
        if not rows:
            t.p("問い合わせはありません。")
        if offset:
            link("前へ", inquiry_actions.destination(scope, max(0, offset - 20)))
        if len(rows) > 20:
            link("次へ", inquiry_actions.destination(scope, offset + 20))
    if snapshot["selected"]:
        provider_inquiry_panel(snapshot)
