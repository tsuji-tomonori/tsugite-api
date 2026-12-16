"""監査履歴画面の部品とルートを定義する。"""

from actions.logs import load_logs
from components.logs import logs_view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "audit-logs",
        "監査履歴",
        lambda: logs_view("audit"),
        load_logs,
        group="組織・管理",
        order=100,
        clear_on_load=("log_rows", "dims", "workspace", "audit_list_retry_pending"),
        purpose="監査対象のアクセス履歴を検索して確認します。",
    ),
)
