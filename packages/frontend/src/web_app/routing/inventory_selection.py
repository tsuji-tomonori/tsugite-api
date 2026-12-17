"""提供一覧から選んだ既存商品の表示に、取得済みの同じ一覧だけを使う。"""

from typing import Any, NamedTuple

from js import window
from runtime.portal_ui import ctx, route, viewer


class InventoryPage(NamedTuple):
    """同じ閲覧者と提供範囲が取得した一覧の一ページ。"""

    scope: tuple[str, frozenset[str]]
    origin: str
    rows: list[dict[str, Any]]


class InventorySelection(NamedTuple):
    """取得済みのページと、その中で選んだ既存商品を結ぶ。"""

    detail: str
    listing: InventoryPage


def inventory_scope() -> tuple[str, frozenset[str]] | None:
    """現在の通常セッションと、既に許可されている提供一覧にだけ状態を結び付ける。"""
    user = ctx.get("me") or {}
    if (subject := viewer()) and "inventory" in user.get("allowed_screens", ()):
        return subject, frozenset(user.get("owners", ()))
    return None


def begin_inventory_read() -> tuple[object, str, tuple[str, frozenset[str]] | None]:
    """一覧を再取得する間は、前回の行を詳細の補助一覧に使わない。"""
    token = object()
    ctx["inventory_read"] = token
    ctx.pop("inventory_loaded", None)
    return token, str(window.location.hash), inventory_scope()


def record_inventory_read(
    read: tuple[object, str, tuple[str, frozenset[str]] | None], rows: list[dict[str, Any]]
) -> None:
    """応答が同じ取得・利用者・一覧URLに対応している場合だけ保持する。"""
    token, origin, scope = read
    if (
        scope is not None
        and route() == "inventory"
        and inventory_scope() == scope
        and str(window.location.hash) == origin
        and ctx.get("inventory_read") is token
    ):
        ctx["inventory_loaded"] = InventoryPage(scope, origin, rows)


def current_selection() -> InventorySelection | None:
    """取得結果と詳細が一致する間だけ、同じ提供一覧を選択済みとする。"""
    active: object = ctx.get("inventory_active")
    detail = ctx.get("detail")
    if (
        isinstance(active, InventorySelection)
        and route() == active.detail
        and detail
        and active.detail == "api/" + detail["id"]
        and valid_inventory(active.listing)
    ):
        return active
    return None


def valid_inventory(listing: InventoryPage) -> bool:
    """一覧の作業中に得た行を、別の検索応答や提供範囲に持ち越さない。"""
    return (
        listing.scope == inventory_scope()
        and listing is ctx.get("inventory_loaded")
        and listing.rows is ctx.get("rows")
    )


def choose_inventory_detail(asset_id: str, event: Any) -> None:
    """通常のクリックとEnterの場合だけ、選んだ行を記録する。"""
    if event.ctrlKey or event.metaKey or event.shiftKey or event.altKey:
        return
    ctx.pop("inventory_target", None)
    if route() == "inventory":
        listing: object = ctx.get("inventory_loaded")
        if not isinstance(listing, InventoryPage) or listing.origin != str(window.location.hash):
            return
    elif active := current_selection():
        listing = active.listing
    else:
        return
    if valid_inventory(listing) and any(row["id"] == asset_id for row in listing.rows):
        ctx["inventory_target"] = InventorySelection("api/" + asset_id, listing)


def enter_inventory_detail(page: str, *, visible: bool, same_location: bool) -> str | None:
    """手元で選んだ同じ商品だけ復元し、直接の詳細URLには一覧を付けない。"""
    target: object = ctx.pop("inventory_target", None)
    if target is None and same_location:
        target = ctx.get("inventory_active")
    ctx.pop("inventory_active", None)
    if not page.startswith("api/") or not visible:
        ctx.pop("inventory_loaded", None)
        return None
    if (
        isinstance(target, InventorySelection)
        and target.detail == page
        and valid_inventory(target.listing)
    ):
        ctx["inventory_active"] = target
        return target.listing.origin.removeprefix("#/")
    ctx.pop("inventory_loaded", None)
    return None
