"""URL変更時の画面とデータを更新する。"""

from __future__ import annotations

import asyncio
from typing import Any
from urllib.parse import parse_qs, urlencode

from apis import client
from apis import messages as messages_api
from apis import session as session_api
from js import window
from runtime.console_path import ConsolePathHandoff, apply_path_handoff, clear_path_handoff
from runtime.portal_ui import ctx, discard_grant_comparison, route, viewer

from routing.inventory_selection import enter_inventory_detail
from routing.screen_registry import resolve
from routing.workspace_path import directory_page, split_location


def can_leave() -> bool:
    """未保存の入力や一度だけ表示する値を閉じる前に確認する。"""
    if ctx.get("editor_dirty") or ctx.get("issued_key"):
        if not window.confirm(
            "未保存の入力または一度だけ表示される認証情報があります。この画面を離れますか？"
        ):
            ctx["keep_form"] = True
            return False
    ctx.pop("editor_dirty", None)
    return True


def before_unload(event: Any) -> None:
    """タブを閉じるときも入力を保護する。"""
    if ctx.get("editor_dirty") or ctx.get("issued_key"):
        event.preventDefault()
        event.returnValue = ""


async def history_changed() -> None:
    """戻る・進む・リンク移動で入力を破棄するか確かめる。"""
    if ctx.get("loaded_hash") != str(window.location.hash):
        if not can_leave():
            window.history.pushState(None, "", ctx["loaded_hash"])
            return
        if browser := getattr(window, "portalUX", None):
            browser.loading()
    if window.matchMedia("(max-width: 780px)").matches:
        ctx["nav_open"] = False
    # 取得中の同じ操作はまとめられるので、読み終えた時点のURLまで追う。
    while True:
        requested = str(window.location.hash)
        try:
            await load(restore_history=True)
        except client.ResponseError as error:
            if error.status == 401 or requested == str(window.location.hash):
                raise
        if requested == str(window.location.hash):
            return


def catalog_url(page: str) -> str:
    """一覧の検索条件を共有できるURLにする。"""
    values = {
        "q": ctx["query"],
        "size": str(ctx["size"]) if ctx.get("size", 12) in (24, 48) else "",
        "environment": ctx["env"],
        "tag": ctx["tag"],
        "page": str(ctx["page"]) if ctx["page"] != 1 else "",
    }
    query = urlencode({key: val for key, val in values.items() if val})
    return page + ("?" + query if query else "")


def registration_return() -> str:
    """新規登録を開いた利用者に限り、元の提供一覧を返す。"""
    subject, origin = ctx.get("registration_origin", (None, "inventory"))
    return origin if subject and subject == viewer() else "inventory"


def set_catalog_location(state: dict[str, Any], location: str) -> None:
    """指定した状態へ、一覧のURLにある検索条件だけを設定する。"""
    params = parse_qs(location.partition("?")[2])
    number = params.get("page", ["1"])[0]
    size = params.get("size", ["12"])[0]
    state.update(
        query=params.get("q", [""])[0],
        size=int(size) if size in ("24", "48") else 12,
        env=params.get("environment", [""])[0],
        tag=params.get("tag", [""])[0],
        page=int(number)
        if number.isascii() and number.isdigit() and 0 < len(number) <= 8 and int(number) > 0
        else 1,
    )


async def go(
    page: str,
    *,
    query: str | None = None,
    show_section: bool = False,
    focus_heading: bool = False,
    console_path: ConsolePathHandoff | None = None,
) -> None:
    """画面履歴を更新して遷移する。"""
    if page != route() and not can_leave():
        return
    if query is not None or (page in ("catalog", "inventory") and page != route()):
        ctx.update(page=1, query=query or "", env="", tag="", size=12)
    if window.matchMedia("(max-width: 780px)").matches:
        ctx["nav_open"] = show_section
    target = catalog_url(page) if page in ("catalog", "inventory") else page
    if target != route() and (browser := getattr(window, "portalUX", None)):
        browser.loading()
    window.history.pushState(None, "", "#/" + target)
    if console_path is None:
        await load()
    else:
        try:
            await load(console_path=console_path)
        finally:
            if ctx.get("console_path_pending") is console_path:
                ctx.pop("console_path_pending")
    if show_section:
        ctx.update(section_open=True, navigation_focus="group")
    if focus_heading:
        ctx["navigation_focus"] = "heading"
    window.scrollTo(0, 0)


async def load(*, restore_history: bool = False, console_path: ConsolePathHandoff | None = None) -> None:
    """現在のURLに対応する画面データを取得する。"""
    generation = object()
    ctx["navigation_read_generation"] = generation
    clear_path_handoff(ctx)
    if console_path is not None:
        ctx["console_path_pending"] = console_path
    discard_grant_comparison()
    ctx.pop("managed_grants_needs_read", None)
    if not ctx["me"]:
        return
    ctx.pop("section_open", None)
    target_hash = str(window.location.hash)
    page = route()
    if page.startswith("tasks/") and target_hash != ctx.get("loaded_hash"):
        previous = str(ctx.get("loaded_hash", "")).removeprefix("#/")
        if not previous.startswith("api/"):
            ctx["ticket_origin"] = "inbox" if previous.partition("?")[0] == "inbox" else "tasks"
    if page in ("catalog", "inventory"):
        set_catalog_location(ctx, target_hash)
    screen = resolve(page)
    if page != "keys":
        ctx.pop("issued_key", None)
    previous = ctx["me"]
    try:
        user, badge = await asyncio.gather(session_api.me(), messages_api.unread())
    except Exception:
        if ctx.get("navigation_read_generation") is not generation:
            return
        if ctx["me"] is previous:
            ctx["me"] = {**previous, "allowed_screens": []}
        raise
    if (
        ctx.get("navigation_read_generation") is not generation
        or str(window.location.hash) != target_hash
        or not ctx["me"]
    ):
        return
    ctx["me"] = user
    ctx["badge"] = badge["unread"]
    ctx["actionable"] = badge.get("actionable", 0)
    if (
        screen
        and restore_history
        and screen.visible(user)
        and screen.restore_history
        and screen.restore_history()
    ):
        return
    origin = str(ctx.get("loaded_hash", "")).removeprefix("#/")
    if target_hash != ctx.get("loaded_hash"):
        if page == "register" and origin.partition("?")[0] == "inventory":
            if (subject := user.get("subject")) and subject == previous.get("subject"):
                ctx["registration_origin"] = (subject, origin)
        elif page != "register":
            ctx.pop("registration_origin", None)
    inventory_origin = enter_inventory_detail(
        page,
        visible=bool(screen and screen.visible(user)),
        same_location=origin.partition("?")[0] == page,
    )
    keep_catalog = (
        screen
        and screen.path in ("api/", "apply/")
        and screen.visible(user)
        and user.get("subject")
        and previous.get("subject") == user.get("subject")
        and "catalog" in user.get("allowed_screens", ())
    )
    if not keep_catalog:
        ctx.pop("catalog_detail_origin", None)
        ctx.pop("catalog_detail_rows", None)
        ctx.pop("catalog_detail_panel", None)
    if screen and screen.path in ("api/", "apply/", "edit/") and target_hash != ctx.get("loaded_hash"):
        asset = page.split("/", 1)[1]
        previous_path = origin.partition("?")[0]
        if keep_catalog and screen.path == "api/":
            catalog_origin = ctx.pop("catalog_detail_origin", None)
            if previous_path == "catalog":
                ctx["catalog_detail_origin"] = origin
            elif (
                catalog_origin
                and previous_path.startswith(("api/", "apply/"))
                and (
                    previous_path == page
                    or any(row["id"] == asset for row in ctx.get("catalog_detail_rows", ()))
                )
            ):
                ctx["catalog_detail_origin"] = origin = catalog_origin
        if previous_path in ("api/" + asset, "apply/" + asset, "edit/" + asset):
            origin_list = str(ctx.get("api_list_origin", ""))
            if origin_list.partition("?")[0] in ("catalog", "inventory") or previous_path == page:
                origin = origin_list
        review = (
            screen.path == "api/"
            and origin.startswith("tasks/REV-")
            and origin.endswith("/publication/" + asset)
        )
        if review:
            # 戻る・進むでは各履歴に残した審査タスクからの距離を使う。
            depth = window.history.state
            if not isinstance(depth, int):
                depth = ctx.get("review_page_depth", 0) + 1 if previous_path == page else 1
                window.history.replaceState(depth, "", target_hash)
            ctx["review_page_depth"] = depth
        ctx["api_list_origin"] = inventory_origin or (
            origin if review or origin.partition("?")[0] in ("catalog", "inventory") else screen.parent
        )
    if page == "members" and target_hash != ctx.get("loaded_hash"):
        admins = parse_qs(target_hash.partition("?")[2]).get("scope") == ["admin"]
        if admins != bool(ctx.get("member_admins")):
            ctx.update(member_admins=admins, member_prefix="", member_cursor="", member_cursors=[""])
    if page == "tasks" and target_hash != ctx.get("loaded_hash"):
        ctx["task_from_notifications"] = ctx.get("loaded_hash") == "#/notifications"
    root, parts = split_location(page)
    previous_root, previous_parts = split_location(origin)
    if root != previous_root or not parts or directory_page(parts) is not None:
        ctx.pop("directory_origin", None)
    elif (root in ("departments", "projects") or root.startswith("attributes/")) and (
        not previous_parts or directory_page(previous_parts) is not None
    ):
        ctx["directory_origin"] = origin
    ctx["loaded_hash"] = target_hash
    if (selection := ctx.get("audit_pair_target")) and page != selection[0]:
        ctx.pop("audit_pair_target", None)
    if screen:
        for key in screen.clear_on_load:
            ctx.pop(key, None)
        if page == "tasks":
            filters = parse_qs(target_hash.partition("?")[2])
            if filters.get("scope") == ["actionable"]:
                ctx["board"] = {"scope": "actionable", "lane": "すべて"}
            elif filters.get("lane") == ["completed"]:
                ctx["board"] = {"scope": "all", "lane": "完了"}
            elif filters.get("lane") == ["reviews"]:
                ctx["board"] = {"scope": "all", "lane": "判断履歴"}
        if screen.visible(user) and screen.load_data:
            await screen.load_data(page)
            if (
                console_path is not None
                and str(window.location.hash) == target_hash
                and ctx.get("me") is user
            ):
                apply_path_handoff(ctx, console_path, page)
