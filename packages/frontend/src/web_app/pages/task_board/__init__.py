"""通知から開くタスクボードを登録する。"""

from actions.task_board import load_board
from components.task_board import task_board
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "tasks",
        "タスクボード",
        task_board,
        load_board,
        group="タスク",
        order=0,
        clear_on_load=("board",),
    ),
)
