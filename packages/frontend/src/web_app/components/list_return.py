"""詳細画面の本文先頭に、対応する一覧へのリンクを表示する。"""

from collections.abc import Callable
from typing import Any

from actions.task_board import select_task
from actions.workspace import kind_label, location
from js import window
from puepy import t
from routing.portal_navigation import registration_return
from routing.workspace_path import member_list_path
from runtime.portal_ui import action, ctx


def list_return(screen_path: str, target: str, visible_title: Callable[[str], str | None]) -> None:
    """親画面の定義を使い、現在の詳細から閲覧できる一覧へ戻す。"""
    board = ctx.get("board") or {}
    selected_task = screen_path in ("tasks", "tasks/") and ("anchor" in board or "selected" in board)
    if screen_path == "tasks" and board.get("selected"):
        target = "tasks"
    if screen_path == "tasks/" and not selected_task and ctx.get("ticket_origin") == "inbox":
        target = "inbox"
    if screen_path == "workspace":
        return
    if screen_path == "attributes/" or target in ("departments", "projects"):
        root, parts = location()
        if not parts or parts[0] == "page":
            return
        target = root
    if screen_path in ("api/", "apply/", "edit/"):
        origin = str(ctx.get("api_list_origin", target))
        if visible_title(origin.partition("?")[0]):
            target = origin
    if target == "members":
        target = member_list_path(bool(ctx.get("member_admins")))
    if screen_path == "register":
        target = registration_return()
    path = target.partition("?")[0]
    if not path or not (label := visible_title(path)):
        return
    if path.startswith("attributes/"):
        label = (kind_label(path)[1] or "属性値") + "一覧"
    elif path in ("logs", "audit-logs", "departments", "projects"):
        label += "一覧"
    if path in ("departments", "projects") or path.startswith("attributes/"):
        target = ctx.get("directory_origin", path)
    attrs = {"on_click": action(select_task)} if selected_task else {}
    if screen_path == "api/" and target.startswith("tasks/REV-"):

        def back_to_task(event: Any) -> None:
            if not (event.ctrlKey or event.metaKey or event.shiftKey or event.altKey):
                event.preventDefault()
                window.history.go(-ctx["review_page_depth"])

        attrs = {"on_click": back_to_task}
    t.a(label + "へ戻る", href="#/" + target, classes="list-return", **attrs)
