"""ログイン後の作業入口を、現在の利用者に許された画面から組み立てる。"""

from components.home import dashboard
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "home",
        "ホーム",
        dashboard,
        group="APIを探す",
        order=15,
        purpose="利用・提供・管理の作業と、自分の通知を確認します。",
    ),
)
