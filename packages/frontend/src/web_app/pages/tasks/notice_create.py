"""利用者に通知を送る画面を定義する。"""

from actions.management_targets import load_targets
from components.notifications import notice_create
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "notifications/create",
        "利用者に通知を送る",
        notice_create,
        load_targets,
        parent="notifications",
        purpose="通知先と本文を指定して利用者に通知を送ります。",
    ),
)
