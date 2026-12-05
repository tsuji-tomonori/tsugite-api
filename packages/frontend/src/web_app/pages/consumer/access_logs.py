"""アクセスログ画面の部品とルートを定義する。"""

from actions.logs import load_logs
from components.activity_filters import filter_form
from components.logs import logs_view, request_link
from routing.screen_registry import Screen
from runtime.portal_ui import INITIAL_STATE

SCREENS = (
    Screen(
        "logs",
        "アクセスログ",
        logs_view,
        load_logs,
        group="APIを使う",
        order=40,
        clear_on_load=("log_rows", "dims", "workspace"),
        examples={
            "log-row": lambda: request_link("example-request", "logs/example-request"),
            "logs": lambda: filter_form(
                False, INITIAL_STATE["filters"], [], {}, scope="personal", request_id="example-request"
            ),
        },
        purpose="APIの呼び出し履歴を検索し、対象のリクエストを開きます。",
    ),
)
