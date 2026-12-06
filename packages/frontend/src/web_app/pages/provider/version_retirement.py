"""提供者が公開版の提供終了を予約する画面を登録する。"""

from components.version_retirement import load_version, view
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "version-retirement/",
        "旧版の提供終了を予約",
        view,
        load_version,
        parent="inventory",
        clear_on_load=("retiring_version",),
        purpose="環境別の提供終了日時と移行先を設定し、該当する利用者に通知します。",
    ),
)
