"""アラート画面の部品とルートを定義する。"""

from __future__ import annotations

from actions.management_targets import load_targets
from apis import activity as activity_api
from components.alerts import alerts_view, rule_form
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_alerts(_page: str) -> None:
    """設定可能な対象と現在のルールを読み込む。"""
    await load_targets()
    ctx["rules"] = await activity_api.alerts()


SCREENS = (
    Screen(
        "alerts",
        "アラート",
        alerts_view,
        load_alerts,
        group="組織・管理",
        order=80,
        examples={"alerts": lambda: rule_form(example.TARGETS, expanded=True)},
        purpose="監視対象と通知条件を設定し、アラートを管理します。",
    ),
)
