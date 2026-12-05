"""共有URLから開くタスク詳細を登録する。"""

from actions.task_board import load_ticket, restore_board_history
from components.task_board import task_detail_page
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "tasks/",
        "タスク詳細",
        task_detail_page,
        load_ticket,
        parent="tasks",
        restore_history=restore_board_history,
        clear_on_load=("board",),
        purpose="選んだタスクの内容、担当、進捗を確認します。",
    ),
)
