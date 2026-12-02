"""カタログと提供一覧の商品を表示する。"""

from __future__ import annotations

from typing import Any

from actions.catalog import clear_search, jump_page, search, turn_page
from content.button_style import button_classes
from content.guide_search import search as search_guides
from content.input_rules import input_rule
from content.portal_labels import LABEL
from puepy import t
from runtime.portal_ui import action, ctx, route

from components.controls import btn, field
from components.list_layout import disclosure, result_table
from components.product_description import description_excerpt
from components.product_views import publication_status


def cards() -> None:
    """商品一覧と検索・ページ移動を表示する。"""
    catalog_results(ctx, inventory=route() == "inventory")


def catalog_results(ctx: dict[str, Any], *, inventory: bool) -> None:
    """検索条件と該当するAPIを表示する。"""
    count, page, size = ctx["total"], ctx["page"], ctx["size"]
    start = (page - 1) * size + 1 if count else 0
    pages = max(1, (count + size - 1) // size)
    with t.div(classes="list-tools"):
        with t.div(classes="list-count"):
            t.h2(f"API一覧（{count}件）")
        filtered = ctx["query"] or ctx["env"] or ctx["tag"]
        with disclosure("検索条件", status="絞り込み中" if filtered else ""):
            with t.form(classes="searchbar catalog-search", on_submit=action(search)):
                field(
                    "キーワードで検索",
                    "search",
                    text=ctx["query"],
                    placeholder="API名、用途、提供元、操作名",
                )
                field(
                    "提供環境",
                    "filter-env",
                    options=[
                        ("", "すべての環境"),
                        ("sandbox", "検証"),
                        ("staging", "準本番"),
                        ("production", "本番"),
                    ],
                    text=ctx["env"],
                )
                tags = sorted(set(ctx["available_tags"]) | ({ctx["tag"]} if ctx["tag"] else set()))
                field(
                    "タグ",
                    "filter-tag",
                    options=[("", "すべてのタグ"), *((tag, tag) for tag in tags)],
                    text=ctx["tag"],
                )
                t.button("検索", type="submit", classes=button_classes("view"))
    if not inventory and ctx["query"] and not ctx["env"]:
        matches = search_guides(ctx["query"])
        if matches:
            with t.details(classes="list-disclosure", open=not count):
                t.summary(f"関連するマニュアル（{len(matches)}件）")
                with t.ul():
                    for guide in matches:
                        with t.li():
                            t.a(guide.title, href="#/guide/" + guide.id)
    if not count:
        with t.div(classes="empty"):
            t.h3("該当するAPIはありません。")
            t.p("キーワード・提供環境・タグを変更して検索してください。")
            if filtered:
                btn("条件をクリア", clear_search, intent="view")
        return
    headings = ["API名", "用途", "提供元", "提供環境"]
    if inventory:
        headings.append("公開状態")
    with result_table("API一覧", headings):
        for row in ctx["rows"]:
            with t.tr():
                with t.th(scope="row"):
                    t.a(row["name"], href="#/api/" + row["id"], classes="asset-title")
                    for status in sorted(ctx.get("catalog_status", {}).get(row["id"], [])):
                        t.small(LABEL[status], classes="request-status")
                    if row.get("tags"):
                        t.small("タグ　" + "、".join(row["tags"]), classes="muted")
                t.td(description_excerpt(row["summary"]), classes="description")
                t.td(row["owner"])
                t.td("、".join(LABEL[env] for env in row["environments"]) or "—")
                if inventory:
                    t.td(publication_status(row))
    if pages > 1:
        with t.div(classes="pager"):
            if page > 1:
                btn("前へ", turn_page, page - 1, intent="view")
            t.span(f"{start}–{min(count, page * size)} 件を表示")
            t.span(f"{page} / {pages} ページ")
            with t.form(classes="btn-grouping", on_submit=action(jump_page)):
                with t.label():
                    t.span("ページ番号")
                    t.input(
                        id="catalog-page",
                        type="number",
                        min=1,
                        max=pages,
                        value=page,
                        required=input_rule("catalog-page"),
                    )
                t.button("移動", type="submit", classes=button_classes("view"))
            if page < pages:
                btn("次へ", turn_page, page + 1, intent="view")
