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
        primary_action="現在の段階で担当する操作を選ぶ。承認と却下では結果が異なるため、却下時は理由と対象を確認する。",
        purpose="選んだタスクの内容、担当、進捗を確認します。",
    ),
)
