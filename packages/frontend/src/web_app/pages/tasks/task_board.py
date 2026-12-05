"""通知から開くタスクボードを登録する。"""

from actions.task_board import load_board, restore_board_history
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
        menu_label="自分の対応待ち",
        own_heading=True,
        restore_history=restore_board_history,
        clear_on_load=("board",),
        purpose="自分が対応するタスクを探し、進捗を確認します。",
    ),
)
