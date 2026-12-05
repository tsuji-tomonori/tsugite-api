"""APIクライアントの実行履歴を登録する。"""

from actions.console import load_console
from components.request_history import history_view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "console-history",
        "実行履歴",
        history_view,
        load_console,
        parent="console",
        purpose="APIクライアントで実行したリクエストの履歴を確認します。",
    ),
)
