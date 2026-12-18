"""商品の説明をMarkdownからポータルの表示要素に組み立てる。"""

from collections.abc import Iterator
from typing import Any, cast

import mistune
from content.input_rules import PRODUCT_DESCRIPTION_LENGTH_ERROR, PRODUCT_DESCRIPTION_MAX
from puepy import t
from puepy.core import Component

_parse = mistune.create_markdown(renderer="ast", plugins=["table"])
_TAGS = {
    "paragraph": "p",
    "strong": "strong",
    "emphasis": "em",
    "list_item": "li",
    "table": "table",
    "table_body": "tbody",
    "table_row": "tr",
    "codespan": "code",
    "block_code": "pre",
    "block_quote": "blockquote",
}


def _tokens(source: str) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], _parse(source))


def _render(tokens: list[dict[str, Any]]) -> None:
    for token in tokens:
        kind = token["type"]
        children = token.get("children", [])
        attrs = token.get("attrs", {})
        tag = _TAGS.get(kind)
        if kind == "heading":
            tag = "h" + str(max(2, attrs["level"]))
        elif kind == "list":
            tag = "ol" if attrs["ordered"] else "ul"
        elif kind == "table_cell":
            tag = "th" if attrs["head"] else "td"
        if tag:
            with getattr(t, tag)(**({"scope": "col"} if tag == "th" else {})):
                if "raw" in token:
                    t(token["raw"])
                _render(children)
        elif kind == "table_head":
            with t.thead(), t.tr():
                _render(children)
        elif kind in ("softbreak", "linebreak"):
            t.br()
        elif "raw" in token:
            t(token["raw"])
        else:
            _render(children)


def asset_description(source: str) -> None:
    """見出し・表・リストなどを描画し、入力されたHTMLは文字として表示する。"""
    with t.div(classes="product-description"):
        _render(_tokens(source))


def _words(tokens: list[dict[str, Any]]) -> Iterator[str]:
    for token in tokens:
        if "raw" in token:
            yield token["raw"]
        else:
            yield from _words(token.get("children", []))
        if token["type"] in (
            "heading",
            "paragraph",
            "list_item",
            "table_cell",
            "softbreak",
            "linebreak",
        ):
            yield " "


def description_excerpt(source: str) -> str:
    """一覧用に書式記号を除き、先頭の120文字に収める。"""
    text = " ".join("".join(_words(_tokens(source))).split())
    return text if len(text) <= 120 else text[:119] + "…"


@t.component()
class DescriptionPreview(Component):
    props = ["source"]
    source: str

    def initial(self) -> dict[str, str]:
        """保存済みの原文をプレビューの初期値にする。"""
        return {"text": self.source}

    def populate(self) -> None:
        """入力した文字数と商品詳細での表示を示す。"""
        text = self.state["text"]
        t.small(f"{len(text)} / {PRODUCT_DESCRIPTION_MAX:,}文字")
        if len(text) > PRODUCT_DESCRIPTION_MAX:
            t.p(PRODUCT_DESCRIPTION_LENGTH_ERROR)
        elif text:
            asset_description(text)
