"""カタログの検索状態を管理する。"""

from __future__ import annotations

from apis import access
from apis import products as products_api
from js import window
from routing.portal_navigation import catalog_url, load
from runtime.portal_ui import ctx, route, value


async def search() -> None:
    """入力条件で先頭ページを検索する。"""
    ctx.update(query=value("search"), env=value("filter-env"), tag=value("filter-tag"), page=1)
    await turn_page(1)


async def change_size() -> None:
    """表示件数を変更して先頭ページから表示する。"""
    ctx["size"] = int(value("catalog-size"))
    await turn_page(1)


async def clear_search() -> None:
    """すべての検索条件を解除する。"""
    ctx.update(query="", tag="", env="")
    await turn_page(1)


async def turn_page(n: int) -> None:
    """指定ページを開く。"""
    ctx["page"] = n
    window.history.pushState(None, "", "#/" + catalog_url(route()))
    await load()
    window.scrollTo(0, 0)


async def load_catalog(page: str) -> None:
    """条件と閲覧権限に合う商品を取得する。"""
    params = {"inventory": str(page == "inventory").lower(), "page": ctx["page"], "q": ctx["query"]}
    if ctx.get("size") in (24, 48):
        params["size"] = ctx["size"]
    if ctx["env"]:
        params["environment"] = ctx["env"]
    if ctx["tag"]:
        params["tag"] = ctx["tag"]
    result = await products_api.catalog(params)
    statuses: dict[str, set[str]] = {}
    if "statuses" in result:
        statuses = {key: set(values) for key, values in result["statuses"].items()}
    elif page == "catalog" and result["items"]:
        for grant in await access.request_list(False):
            if grant["status"] in ("approved", "pending"):
                statuses.setdefault(grant["asset_id"], set()).add(grant["status"])
    ctx.update(
        catalog_status=statuses,
        available_tags=result.get("available_tags", []),
        rows=result["items"],
        total=result["total"],
        page=result["page"],
        size=result["page_size"],
    )
