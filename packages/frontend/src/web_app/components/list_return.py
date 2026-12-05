"""詳細画面の本文先頭に、対応する一覧へのリンクを表示する。"""

from typing import Any

from actions.task_board import select_task
from actions.workspace import kind_label, location
from puepy import t
from routing.screen_registry import Screen, resolve
from runtime.portal_ui import action, ctx


def list_return(screen: Screen, user: dict[str, Any]) -> None:
    """親画面の定義を使い、現在の詳細から閲覧できる一覧へ戻す。"""
    target = screen.parent
    board = ctx.get("board") or {}
    selected_task = screen.path in ("tasks", "tasks/") and ("anchor" in board or "selected" in board)
    if screen.path == "tasks" and board.get("selected"):
        target = "tasks"
    if screen.path == "workspace":
        return
    if screen.path == "attributes/" or target in ("departments", "projects"):
        root, parts = location()
        if not parts or parts[0] == "page":
            return
        target = root
    if screen.path == "api/":
        origin = str(ctx.get("api_list_origin", target))
        if origin.partition("?")[0] in user.get("allowed_screens", ()):
            target = origin
    path = target.partition("?")[0]
    if not path or not (parent := resolve(path)) or not parent.visible(user):
        return
    if parent.path == "attributes/":
        label = (kind_label(path)[1] or "属性値") + "一覧"
    elif path in ("logs", "audit-logs", "departments", "projects"):
        label = parent.page_title() + "一覧"
    else:
        label = parent.page_title()
    attrs = {"on_click": action(select_task)} if selected_task else {}
    t.a(label + "へ戻る", href="#/" + target, classes="list-return", **attrs)
