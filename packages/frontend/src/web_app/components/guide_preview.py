"""実画面の部品から手順に該当する部分を取り出し、操作対象に印を付ける。"""

from collections.abc import Callable
from typing import Any

from content.guide_content import Step
from content.guide_page_paths import preview_url
from js import document
from puepy import t
from puepy.core import Tag


def excerpt(node: Any, targets: tuple[str, ...], context: tuple[str, ...] = ()) -> bool:
    """対象の部品とそのラベル、見出し、隣接する操作を残す。"""
    identifier = "#" + node.attrs.get("id", "")
    label = "".join(part for part in node.children if isinstance(part, str))
    matched = identifier if identifier in targets else label
    if node.attrs.get("aria_label") in targets:
        matched = node.attrs["aria_label"]
    # 同じ選択欄が広い画面ではタブになる。両方を残し、実画面と共通のCSSで切り替える。
    if (choice := node.attrs.get("data_choice_for")) and "#" + choice in targets:
        matched = "#" + choice
    if matched in targets:
        node.attrs["data-guide-target"] = matched
        return True
    if identifier in context:
        return True
    children = list(node.children)
    selected = [part for part in children if isinstance(part, Tag) and excerpt(part, targets, context)]
    if not selected:
        return False
    if node.tag_name == "details":
        node.attrs["open"] = True
    if node.attrs.get("data_listing_panel"):
        node.attrs.pop("hidden", None)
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
    """抜粋から移動先を除き、同じ画面の入力欄とラベルのIDを一意に保つ。"""
    node.attrs.pop("href", None)
    for name in ("id", "for", "aria_labelledby", "aria_describedby", "list"):
        if value := node.attrs.get(name):
            node.attrs[name] = " ".join(prefix + item for item in value.split())
    for child in node.children:
        if isinstance(child, Tag):
            scope_ids(child, prefix)


def example_controls(
    targets: tuple[str, ...], prefix: str, draw: Callable[[], None], *, context: tuple[str, ...] = ()
) -> None:
    """実際の操作部品を使い、入力できない画面例を独立したIDで表示する。"""
    with t.div(classes="guide-preview", inert=True) as preview:
        draw()
    excerpt(preview, targets, context)
    scope_ids(preview, prefix)


def step_preview(step: Step, number: int, article_id: str, draw: Callable[[], None]) -> None:
    """現在の手順の下に、操作箇所を強調した閲覧専用の抜粋を置く。"""
    identity = f"{article_id}-{number}"
    mode = str(document.documentElement.getAttribute("data-mode")) if document else "auto"
    with t.figure():
        t.figcaption(f"手順{number}　{step.location}（赤枠が操作箇所）")
        example_controls(step.targets, f"guide-{number}-", draw)
        t.a(
            "画面全体を表示（別タブ）",
            href=preview_url(identity, mode),
            data_guide_page=identity,
            target="_blank",
            rel="noopener",
            aria_label=f"{step.location}の画面全体を表示（別タブ）",
        )


def sync_preview_links(doc: Any, mode: str) -> None:
    """本文を描画し直さず、次に別タブで開く見本だけを選択したモードに合わせる。"""
    for link in doc.querySelectorAll("a[data-guide-page]"):
        link.setAttribute("href", preview_url(str(link.getAttribute("data-guide-page")), mode))
