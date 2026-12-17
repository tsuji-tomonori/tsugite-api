"""カタログと提供一覧の商品を表示する。"""

from __future__ import annotations

from functools import partial
from typing import Any

from actions.catalog import change_size, clear_search, retry_catalog, search, turn_page
from content.access_log_display import local_time
from content.button_style import button_classes
from content.guide_search import search as search_guides
from content.portal_labels import LABEL
from puepy import t
from routing.inventory_selection import choose_inventory_detail
from runtime.portal_ui import action, ctx, route

from components.controls import btn, field
from components.list_layout import disclosure, result_table
from components.pagination import pagination
from components.product_description import description_excerpt
from components.product_views import publication_status


def cards() -> None:
    """商品一覧と検索・ページ移動を表示する。"""
    inventory = route() == "inventory"
    catalog_results(ctx, inventory=inventory, comparison=not inventory)


def catalog_results(ctx: dict[str, Any], *, inventory: bool, comparison: bool = False) -> None:
    """検索条件と該当するAPIを表示する。"""
    count, page, size = ctx["total"], ctx["page"], ctx["size"]
    screen = "inventory" if inventory else "catalog"
    unavailable = ctx.get("catalog_load_failed") == screen
    expanded = bool(ctx.pop("catalog_retry_filters", False))
    start = (page - 1) * size + 1 if count else 0
    pages = max(1, (count + size - 1) // size)
    with t.div(classes="list-tools inventory-tools" if inventory else "list-tools"):
        with t.div(classes="list-count"):
            title = "API一覧" if unavailable else f"API一覧（{count}件）"
            if inventory and not unavailable:
                with t.h2(aria_label=title):
                    t.span(title, classes="inventory-count-full")
                    t.span(f"{count}件", classes="inventory-count-short", aria_hidden="true")
            else:
                t.h2(title)
        filtered = ctx["query"] or ctx["env"] or ctx["tag"]
        with t.form(on_submit=action(search, screen), classes="catalog-search"):
            with t.div(classes="catalog-keyword"):
                field(
                    "キーワードで検索",
                    "search",
                    text=ctx["query"],
                    placeholder="API名・用途などで検索",
                )
                t.button("検索", type="submit", classes=button_classes("view"))
            with disclosure(
                "詳細な検索条件",
                status="絞り込み中" if filtered else "",
                expanded=expanded,
                resume=True,
            ):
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
                field(
                    "表示件数",
                    "catalog-size",
                    options=[(str(n), f"{n}件") for n in (12, 24, 48)],
                    text=str(size),
                    on_change=action(change_size, screen),
                )
                if not inventory and filtered and count and not unavailable:
                    btn("条件をクリア", clear_search, screen, intent="view")
    if unavailable:
        with t.div(classes="empty catalog-unavailable"):
            with t.div(role="alert"):
                t.h3(
                    "提供するAPIを読み込めませんでした"
                    if inventory
                    else "APIカタログを読み込めませんでした"
                )
                t.p("同じ条件で再試行できます。")
            btn("一覧を再試行", retry_catalog, intent="view")
        return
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
            if inventory and not filtered:
                t.h3("まだAPIを登録していません。")
                t.a("APIを登録する", href="#/register", classes=button_classes("execute"))
            else:
                t.h3("該当するAPIはありません。")
                t.p("キーワード・提供環境・タグを変更して検索してください。")
            if filtered:
                btn("条件をクリア", clear_search, screen, intent="view")
        return
    statuses = ctx.get("catalog_status")
    headings = ["API名", "用途", "更新日", "提供情報"]
    if inventory:
        headings.append("公開状態")
    with result_table("API一覧", headings, comparison=comparison):
        for row in ctx["rows"]:
            with t.tr():
                with t.th(scope="row"):
                    attrs = {}
                    if inventory:
                        attrs["on_click"] = lambda event, key=row["id"]: choose_inventory_detail(
                            key, event
                        )
                    t.a(
                        row["name"],
                        href="#/api/" + row["id"],
                        classes="asset-title",
                        data_list_row="true",
                        **attrs,
                    )
                    if row.get("sample"):
                        t.small("サンプルAPI", classes="muted")
                    elif row["environments"] == ["sandbox"]:
                        t.small("検証環境のみ", classes="muted")
                    if not inventory and statuses is not None:
                        active = statuses.get(row["id"], ())
                        if active:
                            for status in sorted(active):
                                t.small(LABEL[status], classes="request-status")
                        else:
                            t.small("申請なし", classes="muted")
                    if row.get("tags"):
                        t.small("タグ　" + "、".join(row["tags"]), classes="muted")
                t.td(description_excerpt(row["summary"]), classes="description")
                t.td(local_time(row["updated_at"]) if row.get("updated_at") else "—")
                with t.td(), t.details():
                    t.summary("提供元・環境")
                    t.p(
                        row["owner"]
                        + " · "
                        + ("、".join(LABEL[env] for env in row["environments"]) or "—")
                    )
                if inventory:
                    t.td(publication_status(row))
    if pages > 1:
        t.span(f"{start}–{min(count, page * size)} 件を表示")
        pagination(
            "API一覧のページ", page, pages, partial(turn_page, screen), status=f"{page} / {pages} ページ"
        )
