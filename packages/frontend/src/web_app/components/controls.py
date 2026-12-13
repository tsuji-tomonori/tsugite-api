"""複数画面で使うボタンと入力欄を描画する。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from content.button_style import ButtonIntent, button_classes
from content.input_rules import input_rule
from puepy import t
from puepy.core import Tag
from routing.portal_navigation import go
from runtime.portal_ui import action


def btn(
    label: str,
    fn: Callable[..., Awaitable[None]] | None,
    *args: Any,
    intent: ButtonIntent,
    list_path: str | None = None,
) -> Tag:
    """ボタンを作り、一覧へ戻る操作で必要なときだけ移動先を記録する。"""
    return t.button(
        label,
        type="button",
        classes=button_classes(intent),
        **({"on_click": action(fn, *args)} if fn is not None else {}),
        **({"data_list_row": "#/" + list_path} if list_path is not None else {}),
    )


def link(label: str, path: str, *, button: bool = False, resume: bool = False) -> None:
    """ポータル画面へのリンクを描画する。"""
    attrs = {"classes": button_classes("view")} if button else {}
    if resume or path.endswith("/create"):
        attrs["data_list_row"] = "true"
    t.a(label, href="#/" + path, on_click=action(go, path), **attrs)


def field(
    label: str,
    name: str,
    options: Sequence[tuple[str, str]] | None = None,
    textarea: bool = False,
    text: str = "",
    placeholder: str = "",
    required: bool | None = None,
    on_change: Callable[[Any], None] | None = None,
    disabled: bool = False,
    *,
    rule: str | None = None,
    declared: bool = False,
) -> None:
    """ラベルと必須表示を持つ入力欄を作る。"""
    with t.label(classes="field"):
        if required is not None:
            label += "（必須）" if required else "（任意）"
        else:
            required = input_rule(rule or name, declared)
        t.span(label, id=name + "-label")
        if options is not None:
            with t.select(
                id=name,
                required=bool(required),
                disabled=disabled,
                aria_labelledby=name + "-label",
                classes="form-select",
                **({"on_change": on_change} if on_change else {}),
            ):
                for key, title in options:
                    t.option(title, value=key, selected=(key == text))
        elif textarea:
            t.textarea(
                text, id=name, classes="form-control", required=bool(required), placeholder=placeholder
            )
        else:
            t.input(
                id=name,
                value=text,
                classes="form-control",
                required=bool(required),
                placeholder=placeholder,
            )
