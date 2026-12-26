"""ヘッダーの入力中に画面とAPIとマニュアルの候補を表示する。"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from apis import products
from apis.client import ResponseError
from content.guide_search import normalize, search
from content.input_rules import input_rule
from js import document
from puepy import t
from runtime.portal_ui import action, ctx

LABEL = "画面・API・マニュアルを検索"
LIMIT = 4


class Suggestions:
    """この検索欄で最後に入力した語句の候補だけを表示する。"""

    def __init__(self, screens: list[tuple[str, str, str]]) -> None:
        self.screens = screens
        self.revision = 0

    def matching_screens(self, query: str) -> list[tuple[str, str]]:
        """メニューにある画面名と表示名を完全一致、前方一致、部分一致の順に探す。"""
        term = normalize(query)
        matches = []
        for path, title, menu_label in self.screens:
            names = [normalize(name) for name in (title, menu_label) if name]
            if any(term in name for name in names):
                rank = (term not in names, not any(name.startswith(term) for name in names))
                matches.append((rank, title, path))
        return [(title, path) for _, title, path in sorted(matches, key=lambda item: item[0])[:LIMIT]]

    def close(self, form: Any) -> None:
        """保留中の検索を無効にして候補を閉じる。"""
        self.revision += 1
        panel = form.querySelector(".search-suggestions")
        panel.hidden = True
        panel.replaceChildren()

    def input(self, event: Any) -> None:
        """確定した入力を少し待って検索する。"""
        field = event.target
        self.close(field.form)
        query = str(field.value).strip()
        if len(query) >= 2 and not getattr(event, "isComposing", False):
            asyncio.ensure_future(self.update(field, query, self.revision))

    async def update(self, field: Any, query: str, revision: int) -> None:
        """入力と画面が変わっていなければ検索結果を表示する。"""
        await asyncio.sleep(0.25)
        if revision != self.revision or not field.isConnected:
            return
        panel = field.form.querySelector(".search-suggestions")
        screens = self.matching_screens(query)
        for title, path in screens:
            self.link(panel, "画面", title, "#/" + path)
        allowed = (ctx.get("me") or {}).get("allowed_screens", ())
        guides = search(query)[:LIMIT] if "guide/" in allowed else []
        for guide in guides:
            self.link(panel, "マニュアル", guide.title, "#/guide/" + guide.id)
        if screens or guides:
            panel.hidden = False
        message = ""
        try:
            result = await products.catalog({"q": query, "page": 1})
            rows = result["items"][:LIMIT] if "api/" in allowed else []
        except ResponseError:
            rows = []
            message = "API候補を取得できませんでした。"
        if revision != self.revision or not field.isConnected:
            return
        first_guide = panel.querySelector("a[href^='#/guide/']") if rows else None
        for row in rows:
            self.link(panel, "API", row["name"], "#/api/" + row["id"], before=first_guide)
        if not screens and not rows and not guides and not message:
            message = "候補が見つかりませんでした。"
        if message:
            status = document.createElement("div")
            status.textContent = message
            panel.appendChild(status)
        panel.hidden = False

    @staticmethod
    def link(panel: Any, kind: str, title: str, href: str, *, before: Any = None) -> None:
        """候補の種類と題名をリンクとして追加する。"""
        link = document.createElement("a")
        link.href = href
        label = document.createElement("small")
        label.textContent = kind
        link.append(label, title)
        if not before:
            panel.appendChild(link)
        else:
            panel.insertBefore(link, before)

    def blur(self, event: Any) -> None:
        """検索欄と候補の外へ移ったら閉じる。"""
        form = event.currentTarget
        if not form.contains(event.relatedTarget):
            self.close(form)

    def keydown(self, event: Any) -> None:
        """上下キーで候補に移り、Escapeで検索欄に戻る。"""
        if event.isComposing or event.key not in ("ArrowDown", "ArrowUp", "Escape"):
            return
        form = event.currentTarget
        panel = form.querySelector(".search-suggestions")
        field = form.querySelector("input")
        if event.key == "Escape":
            event.preventDefault()
            field.focus()
            self.close(form)
            return
        if panel.hidden:
            return
        links = list(panel.querySelectorAll("a"))
        if links:
            event.preventDefault()
            targets = [field, *links]
            index = targets.index(event.target)
            targets[(index + (1 if event.key == "ArrowDown" else -1)) % len(targets)].focus()


def header_search(submit: Callable[[], Awaitable[None]], screens: list[tuple[str, str, str]]) -> None:
    """ヘッダーに横断検索欄を描画する。"""
    suggestions = Suggestions(screens)
    with t.form(
        classes="global-search",
        role="search",
        on_submit=action(submit),
        on_focusout=suggestions.blur,
        on_keydown=suggestions.keydown,
    ):
        t.input(
            id="global-query",
            type="search",
            placeholder="商品・ガイドを検索",
            aria_label=LABEL,
            maxlength="120",
            autocomplete="off",
            aria_controls="global-suggestions",
            on_input=suggestions.input,
            on_compositionend=suggestions.input,
            required=input_rule("global-query"),
        )
        t.span("検索", classes="compact-prompt", aria_hidden="true")
        t.kbd("Ctrl K", aria_hidden="true")
        t.div(id="global-suggestions", classes="search-suggestions", hidden=True, aria_live="polite")
