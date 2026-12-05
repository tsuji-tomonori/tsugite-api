"""利用件数のルール画面を定義する。"""

from actions.management_targets import load_targets
from components.alerts import alert_create
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "alerts/create",
        "利用件数のルール",
        alert_create,
        load_targets,
        parent="alerts",
        purpose="監視する対象と通知条件を指定し、利用件数のルールを登録します。",
    ),
)
