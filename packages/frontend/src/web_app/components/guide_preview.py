"""実画面の部品から手順に該当する部分を取り出し、操作対象に印を付ける。"""

from collections.abc import Callable
from typing import Any

from content.guide_content import Step
from puepy import t
from puepy.core import Tag


def excerpt(node: Any, targets: tuple[str, ...]) -> bool:
    """対象の部品とそのラベル、見出し、隣接する操作を残す。"""
    identifier = "#" + node.attrs.get("id", "")
    label = "".join(part for part in node.children if isinstance(part, str))
    matched = identifier if identifier in targets else label
    if node.attrs.get("aria_label") in targets:
        matched = node.attrs["aria_label"]
    if matched in targets:
        node.attrs["data-guide-target"] = matched
        return True
    children = list(node.children)
    selected = [part for part in children if isinstance(part, Tag) and excerpt(part, targets)]
    if not selected:
        return False
    if node.tag_name == "details":
        node.attrs["open"] = True
    if node.tag_name != "label" and "btn-grouping" not in node.attrs.get("classes", ""):
        node.children = [
            part
            for part in children
            if part in selected
            or (
                isinstance(part, Tag)
                and part.tag_name in ("legend", "summary", "th", "h3")
                and node.tag_name not in ("thead", "tbody")
            )
        ]
    return True


def scope_ids(node: Any, prefix: str) -> None:
    """同じ画面の抜粋が並んでも入力欄とラベルのIDを一意に保つ。"""
    for name in ("id", "for", "aria_labelledby", "aria_describedby", "list"):
        if value := node.attrs.get(name):
            node.attrs[name] = " ".join(prefix + item for item in value.split())
    for child in node.children:
        if isinstance(child, Tag):
            scope_ids(child, prefix)


def step_preview(step: Step, number: int, article_id: str, draw: Callable[[], None]) -> None:
    """現在の手順の下に、操作箇所を強調した閲覧専用の抜粋を置く。"""
    image = f"/guide-screens/{article_id}-{number}.jpg"
    with t.figure():
        with t.a(
            href=image, target="_blank", rel="noopener", aria_label=f"{step.location}の原寸画像を開く"
        ):
            t.img(src=image, alt=step.location, loading="lazy", classes="guide-screen")
        with t.figcaption():
            with t.details():
                t.summary(f"手順{number}　{step.location}（赤枠で操作箇所を確認）")
                with t.div(classes="guide-preview", inert=True) as preview:
                    draw()
                excerpt(preview, step.targets)
                scope_ids(preview, f"guide-{number}-")
