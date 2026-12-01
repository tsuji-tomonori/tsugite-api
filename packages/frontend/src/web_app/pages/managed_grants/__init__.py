"""利用権限の管理画面を登録する。"""

from components.managed_grants import grants_view, load_grants
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "managed-grants",
        "利用権限の管理",
        grants_view,
        load_grants,
        visible=lambda user: bool(user.get("owners") or user.get("leads")),
        description="提供するAPIと担当組織で利用中の権限を確認し、理由を記録して取り消せます。",
        group="組織・管理",
        order=72,
        clear_on_load=("managed_grants",),
    ),
)
