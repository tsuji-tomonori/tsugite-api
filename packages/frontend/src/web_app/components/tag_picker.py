"""商品タグの候補と、個別に取り消せる選択済みタグを表示する。"""

from __future__ import annotations

import re
from typing import Any

from actions.definition_preview import DefinitionEditor
from apis import client, products
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document
from puepy import t
from runtime.portal_ui import ctx, value

from components.controls import btn


def selected_tags() -> list[str]:
    """選択済みタグを画面の順に取得する。"""
    nodes = document.getElementById("selected-tags").children
    return [str(nodes.item(i).value) for i in range(nodes.length)]


def merged_tags(text: str, policy: dict[str, Any], previous: list[str]) -> list[str]:
    """入力中の語を選択済みタグに加え、辞書と件数・文字数の制限を検査する。"""
    pending = re.split("[、，,]", text)
    tags = list(dict.fromkeys(selected_tags() + [tag.strip() for tag in pending if tag.strip()]))
    unknown = set(tags).difference(policy.get("definitions", {}), previous)
    if unknown and not policy.get("allow_custom", True):
        raise client.FieldError({"catalog-tags": "辞書に登録されたタグを選んでください"})
    if len(tags) > 20 or any(len(tag) > 40 for tag in tags):
        raise client.FieldError({"catalog-tags": "タグは1件40文字以内、最大20件です"})
    return tags


def tag_picker(
    initial: list[str], policy: dict[str, Any], editor: DefinitionEditor | None = None
) -> None:
    """タグ名と代表語を検索し、候補または入力した語を個別に確定する。"""
    definitions = policy.get("definitions", {})
    free = policy.get("allow_custom", True)

    def button(group: str, name: str, remove: bool = False) -> None:
        el = document.createElement("button")
        el.type = "button"
        el.value = name
        el.className = button_classes("view") + " tag-chip"
        el.textContent = name + " ×" if remove else name
        el.setAttribute("aria-label", name + ("を削除" if remove else "を選択"))
        document.getElementById(group).appendChild(el)

    def suggest(event: Any = None) -> None:
        entry = value("catalog-tags").casefold()
        document.getElementById("tag-suggestions").replaceChildren()
        document.getElementById("tag-status").textContent = ""
        if not entry:
            return
        selected = set(selected_tags())
        for name, words in definitions.items():
            if name not in selected and (entry in name.casefold() or entry in words.casefold()):
                button("tag-suggestions", name)

    def add(name: str) -> None:
        entry = document.getElementById("catalog-tags")
        selected = selected_tags()
        try:
            tags = merged_tags(name, policy, initial)
        except client.FieldError as exc:
            document.getElementById("tag-status").textContent = str(exc)
            return
        for tag in tags[len(selected) :]:
            button("selected-tags", tag, True)
        entry.value = ""
        ctx["editor_dirty"] = True
        suggest()
        entry.focus()

    async def generate(definition: DefinitionEditor) -> None:
        """現在の商品内容で分類し、未選択の候補を編集可能なタグとして追加する。"""
        status = document.getElementById("tag-status")
        revision = definition.revision
        name, summary = value("name"), value("summary")
        field = document.getElementById("spec")
        upload = document.getElementById("spec-file")
        source, json_file = await definition.read(field, upload)
        if not (name or summary or source.strip()):
            status.textContent = "API名・用途・説明・OpenAPI定義のいずれかを入力してください。"
            ctx["keep_form"] = True
            return
        labels = await products.preview_tags(name, summary, source, json_file)
        if not status.isConnected:
            return
        ctx["keep_form"] = True
        if revision != definition.revision or (name, summary) != (value("name"), value("summary")):
            status.textContent = "入力内容が変わりました。もう一度タグを自動入力してください。"
            return
        current = merged_tags(value("catalog-tags"), policy, initial)
        missing = [tag for tag in labels if tag not in current]
        additions = missing[: 20 - len(current)]
        for tag in additions:
            button("selected-tags", tag, True)
        if additions:
            ctx["editor_dirty"] = True
            suggest()
        if len(additions) < len(missing):
            status.textContent = f"{len(additions)}件追加しました。タグの上限は20件です。"
        elif additions:
            status.textContent = f"{len(additions)}件のタグを追加しました。不要なタグは削除できます。"
        else:
            status.textContent = (
                "一致するタグはすべて入力済みです。"
                if labels
                else "入力内容に一致するタグはありません。"
            )

    def keydown(event: Any) -> None:
        if event.key in ("Enter", ",", "、", "，") and not event.isComposing and event.keyCode != 229:
            event.preventDefault()
            add(value("catalog-tags"))

    def choose(event: Any) -> None:
        if event.target.tagName == "BUTTON":
            add(str(event.target.value))

    def remove(event: Any) -> None:
        if event.target.tagName == "BUTTON":
            event.target.remove()
            ctx["editor_dirty"] = True
            suggest()
            document.getElementById("catalog-tags").focus()

    with t.div(classes="field"):
        with t.label(classes="field"):
            t.span("タグ")
            t.input(
                id="catalog-tags",
                required=input_rule("catalog-tags"),
                classes="form-control",
                placeholder="例　在庫、棚卸",
                aria_describedby="tag-help tag-status",
                on_input=suggest,
                on_keydown=keydown,
            )
        t.small(
            "タグ名や代表語で検索し、候補を選ぶかEnterで追加します。"
            + ("未登録のタグも使えます。" if free else "辞書に登録されたタグだけ追加できます。")
            + "1件40文字、最大20件。空欄なら公開時に自動分類します。",
            id="tag-help",
        )
        with t.div(classes="btn-grouping"):
            t.button(
                "タグを追加",
                type="button",
                classes=button_classes("view"),
                on_click=lambda event: add(value("catalog-tags")),
            )
            if editor is not None:
                btn("入力内容からタグを自動入力", generate, editor, intent="view")
        t.div(
            id="tag-suggestions",
            classes="btn-grouping",
            on_click=choose,
            aria_label="タグ候補",
            role="group",
        )
        with t.div(
            id="selected-tags",
            classes="btn-grouping",
            on_click=remove,
            aria_label="選択済みタグ",
            role="group",
        ):
            for name in initial:
                t.button(
                    name + " ×",
                    type="button",
                    value=name,
                    aria_label=name + "を削除",
                    classes=button_classes("view") + " tag-chip",
                )
        t.small(id="tag-status", role="status")
