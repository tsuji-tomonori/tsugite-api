"""ログイン後の作業入口を、現在の利用者に許された画面から組み立てる。"""

from functools import partial

from components.home import dashboard
from routing.screen_registry import Screen, visible_title
from runtime.portal_ui import ctx

SCREENS = (
    Screen(
        "home",
        "ホーム",
        lambda: dashboard(partial(visible_title, ctx["me"])),
        group="APIを探す",
        order=15,
        primary_action="本人に許可された作業の入口を選ぶ。兼務者は複数の業務を担当するため、役割別に入口を並べる。",
        purpose="利用・提供・管理の作業と、自分の通知を確認します。",
    ),
)
