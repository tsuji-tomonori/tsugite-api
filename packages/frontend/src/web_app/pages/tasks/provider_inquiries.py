"""明示共有した提供元への問い合わせ一覧を登録する。"""

from actions.provider_inquiries import load_provider_inquiries
from components.provider_inquiries import provider_inquiries
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "provider-inquiries",
        "提供元への問い合わせ",
        provider_inquiries,
        load_provider_inquiries,
        group="タスク",
        order=35,
        purpose="提供元と共有した自分または現在の担当の問い合わせを確認します。",
    ),
)
