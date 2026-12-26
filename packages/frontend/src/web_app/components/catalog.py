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


def search_facets(ctx: dict[str, Any]) -> None:
    """提供環境と現在参照できるタグで絞り込む。"""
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


def search_fields(ctx: dict[str, Any], *, comparison: bool) -> None:
    """カタログと操作例で同じキーワード・環境・タグを描画する。"""
    field(
        "キーワードで検索",
        "search",
        text=ctx["query"],
        placeholder="API名・用途などで検索",
    )
    if comparison:
        with t.div(classes="catalog-facets"):
            search_facets(ctx)


def asset_icon(name: str) -> None:
    """商品を見分けるため、用途に対応する絵記号を添える。"""
    symbols = (
        ("配送", "truck"),
        ("出荷", "truck"),
        ("倉庫", "box"),
        ("ピッキング", "truck"),
        ("物流", "truck"),
        ("為替", "transfer"),
        ("カレンダー", "calendar"),
        ("会議室", "calendar"),
        ("予定", "calendar"),
        ("予約", "calendar"),
        ("受付", "clipboard"),
        ("発注", "clipboard"),
        ("会員", "team"),
        ("ユーザー", "team"),
        ("店舗", "team"),
    )
    icon = next((symbol for word, symbol in symbols if word in name), "box")
    t.span("", classes="product-symbol", data_icon=icon, aria_hidden="true")


def use_badges(statuses: dict[str, set[str]] | None, key: str) -> None:
    """状態未取得と申請のない商品を区別して表示する。"""
    if statuses is None:
        t.small("未確認", classes="muted")
    elif active := statuses.get(key):
        for status in sorted(active):
            t.small(LABEL[status], classes="request-status " + status)
    else:
        t.small("申請なし", classes="muted")


def catalog_guide() -> None:
    """閲覧できる利用者を、実際の絞り込みを示すガイドに案内する。"""
    if "guide/" in (ctx.get("me") or {}).get("allowed_screens", ()):
        t.a("カタログの使い方", href="#/guide/apply", classes="catalog-guide", data_icon="book")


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
                search_fields(ctx, comparison=comparison)
                t.button(
                    "検索", type="submit", classes=button_classes("execute" if comparison else "view")
                )
            with disclosure(
                "詳細な検索条件",
                status="絞り込み中" if filtered else "",
                expanded=expanded,
                resume=True,
            ):
                if inventory or not comparison:
                    search_facets(ctx)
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
    headings = [
        "商品・用途",
        "タグ",
        "提供元",
        "環境",
        "公開状態" if inventory else "利用状態",
        "更新日",
    ]
    with result_table("API一覧", headings, comparison=comparison):
        for row in ctx["rows"]:
            with t.tr():
                with t.th(scope="row"):
                    attrs = {}
                    if inventory:
                        attrs["on_click"] = lambda event, key=row["id"]: choose_inventory_detail(
                            key, event
                        )
                    with t.div(classes="product-cell"):
                        asset_icon(" ".join([row["name"], *row.get("tags", [])]))
                        with t.div():
                            t.a(
                                row["name"],
                                href="#/api/" + row["id"],
                                classes="asset-title",
                                data_list_row="true",
                                **attrs,
                            )
                            if row.get("sample"):
                                t.small("サンプルAPI", classes="sample-label")
                            elif row["environments"] == ["sandbox"]:
                                t.small("検証環境のみ", classes="sample-label")
                            t.small(description_excerpt(row["summary"]), classes="description")
                            if not inventory:
                                with t.div(classes="pinned-status"):
                                    use_badges(statuses, row["id"])
                with t.td(classes="catalog-tags"):
                    for tag in row.get("tags") or ():
                        t.span(tag, classes="tag-label")
                    if not row.get("tags"):
                        t.span("—", classes="muted")
                t.td(row["owner"])
                t.td("、".join(LABEL[env] for env in row["environments"]) or "—")
                with t.td(classes="catalog-state"):
                    if inventory:
                        t.span(publication_status(row), classes="request-status")
                    else:
                        use_badges(statuses, row["id"])
                with t.td(classes="catalog-update"):
                    if row.get("updated_at"):
                        timestamp = local_time(row["updated_at"])
                        t.time(timestamp, datetime=row["updated_at"], title=timestamp)
                    else:
                        t.span("—")
    if pages > 1:
        t.span(f"{start}–{min(count, page * size)} 件を表示")
        pagination(
            "API一覧のページ", page, pages, partial(turn_page, screen), status=f"{page} / {pages} ページ"
        )
