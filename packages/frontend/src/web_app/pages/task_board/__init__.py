"""通知から開くタスクボードを登録する。"""

from actions.task_board import load_board
from components.task_board import task_board
from routing.screen_registry import Screen
from runtime.portal_ui import ctx, route

SCREENS = (
    Screen(
        "tasks",
        lambda: (
            "タスク詳細"
            if route() == "tasks" and (ctx.get("board") or {}).get("selected")
            else "タスクボード"
        ),
        task_board,
        load_board,
        group="タスク",
        order=0,
        menu_label="自分の対応待ち",
        clear_on_load=("board",),
    ),
)
