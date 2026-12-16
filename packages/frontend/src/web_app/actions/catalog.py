"""カタログの検索状態を管理する。"""

from __future__ import annotations

from typing import Any

from apis import access, client
from apis import products as products_api
from js import document, window
from routing.inventory_selection import begin_inventory_read, record_inventory_read
from routing.portal_navigation import catalog_url, load
from runtime.portal_ui import ctx, route, value


def current_catalog(screen: str) -> bool:
    """操作を始めた一覧にいるときだけ、検索状態を変更する。"""
    return screen in ("catalog", "inventory") and route() == screen


def read_filters() -> None:
    """一覧に入力中の検索条件を読み取る。"""
    ctx.update(query=value("search"), env=value("filter-env"), tag=value("filter-tag"))


async def search(screen: str) -> None:
    """入力条件で先頭ページを検索する。"""
    if not current_catalog(screen):
        return
    read_filters()
    await turn_page(screen, 1)


async def change_size(screen: str) -> None:
    """表示件数を変更して先頭ページから表示する。"""
    if not current_catalog(screen):
        return
    if screen == "catalog":
        read_filters()
    ctx["size"] = int(value("catalog-size"))
    await turn_page(screen, 1)


async def clear_search(screen: str) -> None:
    """すべての検索条件を解除する。"""
    if not current_catalog(screen):
        return
    ctx.update(query="", tag="", env="")
    await turn_page(screen, 1)


async def turn_page(screen: str, n: int) -> None:
    """指定ページを開く。"""
    if not current_catalog(screen):
        return
    ctx["page"] = n
    window.history.pushState(None, "", "#/" + catalog_url(screen))
    await load()
    window.scrollTo(0, 0)


async def retry_catalog() -> None:
    """カタログと提供一覧を、直前のURLと検索条件を保ったまま取得し直す。"""
    current = route()
    original = str(window.location.hash)
    filters = document.querySelector(".catalog-search [data-list-filters]")
    expanded = bool(filters and filters.open)
    await load()
    if original == str(window.location.hash) and route() == current:
        ctx["catalog_retry_filters"] = expanded
        if not ctx.get("catalog_load_failed"):
            ctx["navigation_focus"] = "heading"


async def load_catalog(page: str) -> None:
    """条件と閲覧権限に合う商品を取得する。"""
    inventory_read = begin_inventory_read() if page == "inventory" else None
    try:
        result = await products_api.catalog(catalog_parameters(page, ctx))
        statuses: dict[str, set[str]] = {}
        if "statuses" in result:
            statuses = {key: set(values) for key, values in result["statuses"].items()}
        elif page == "catalog" and result["items"]:
            for grant in await access.request_list(False):
                if grant["status"] in ("approved", "pending"):
                    statuses.setdefault(grant["asset_id"], set()).add(grant["status"])
    except client.ResponseError as error:
        if error.status is not None and not 500 <= error.status < 600:
            raise
        ctx.update(catalog_load_failed=page, rows=[], total=0, catalog_status={}, available_tags=[])
        return
    ctx.pop("catalog_load_failed", None)
    ctx.update(
        catalog_status=statuses,
        available_tags=result.get("available_tags", []),
        rows=result["items"],
        total=result["total"],
        page=result["page"],
        size=result["page_size"],
    )
    if inventory_read is not None:
        record_inventory_read(inventory_read, result["items"])


def catalog_parameters(page: str, state: dict[str, Any]) -> dict[str, Any]:
    """カタログと詳細の一覧を同じ検索条件で取得する。"""
    params = {"inventory": str(page == "inventory").lower(), "page": state["page"], "q": state["query"]}
    if state.get("size") in (24, 48):
        params["size"] = state["size"]
    if state["env"]:
        params["environment"] = state["env"]
    if state["tag"]:
        params["tag"] = state["tag"]
    return params
