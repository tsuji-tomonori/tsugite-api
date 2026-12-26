"""共通の問い合わせフォームを描画する。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from content.button_style import button_classes
from content.input_rules import input_rule
from puepy import t

from components.controls import link


def inquiry_form(
    state: dict[str, Any],
    on_submit: Callable[[Any], None],
    *,
    max_length: int = 2000,
    cancel_path: str = "",
) -> None:
    """下書きと入力エラーを含む問い合わせ欄を表示する。"""

    def remember(event: Any) -> None:
        state["contact_text"] = str(event.target.value)

    def remember_title(event: Any) -> None:
        state["contact_title"] = str(event.target.value)

    with t.form(classes="chat-inquiry", on_submit=on_submit):
        if cancel_path:
            t.h2("運営への問い合わせ", classes="panel-heading", data_icon="chat")
        else:
            t.p("運営担当者に送信します。回答は「自分の問い合わせ」で確認できます。")
        if error := state.get("inquiry_error"):
            t.p(error, role="alert")
        if cancel_path:
            with t.label(classes="field"):
                t.span("件名（任意）")
                t.input(
                    id="inquiry-title",
                    type="text",
                    value=state.get("contact_title", ""),
                    classes="form-control",
                    maxlength=120,
                    required=input_rule("inquiry-title"),
                    disabled=state.get("sending", False),
                    on_input=remember_title,
                )
        with t.label(classes="field"):
            t.span("問い合わせ内容（必須）")
            t.textarea(
                state.get("contact_text", ""),
                id="inquiry-question",
                classes="form-control",
                minlength=2,
                maxlength=max_length,
                required=input_rule("inquiry-question"),
                disabled=state.get("sending", False),
                on_input=remember,
            )
        if cancel_path:
            t.p(
                "送信後に受付番号が発行されます。回答は「自分の問い合わせ」で確認できます。",
                classes="info-line",
            )
        with t.div(classes="btn-grouping"):
            if cancel_path:
                link("キャンセル", cancel_path, button=True)
            t.button(
                "問い合わせを送信",
                type="submit",
                classes=button_classes("execute"),
                disabled=state.get("sending", False),
            )
