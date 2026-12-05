"""自分のプロフィール画面の部品とルートを定義する。"""

from actions.profile import load_profile
from components.profile import view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "profile",
        "自分のプロフィール",
        view,
        load_profile,
        group="組織・管理",
        personal_menu=True,
        clear_on_load=("member_profile", "profile_directory"),
        purpose="自分のプロフィールを確認・編集します。",
    ),
)
