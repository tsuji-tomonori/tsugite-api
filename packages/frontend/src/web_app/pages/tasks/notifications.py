"""通知画面の部品とルートを定義する。"""

from __future__ import annotations

from actions.management_targets import load_targets
from apis import messages as messages_api
from components.notifications import notice_form, notices_view
from components.work_tabs import NOTICE_TABS, page_links
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_notices(_page: str) -> None:
    """通知先と受信一覧を読み込む。"""
    await load_targets()
    ctx["notices"] = await messages_api.notices(ctx.get("notice_offset", 0))


SCREENS = (
    Screen(
        "notifications",
        "通知",
        notices_view,
        load_notices,
        group="タスク",
        order=40,
        examples={
            "notice-link": lambda: page_links("通知の表示", "notifications", NOTICE_TABS),
            "notice": lambda: notice_form(example.USER, example.TARGETS),
        },
        purpose="届いた通知を確認し、関連する操作を開きます。",
    ),
)
