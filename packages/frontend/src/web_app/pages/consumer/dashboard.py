"""利用状況画面の部品とルートを定義する。"""

from __future__ import annotations

import asyncio

from actions.dashboard_projects import load_project_dashboard
from apis import activity as activity_api
from components.dashboard import dashboard_view
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_dashboard(page: str) -> None:
    """件数・時系列・直近ログを並行して取得する。"""
    if await load_project_dashboard(page):
        return
    results = await asyncio.gather(
        activity_api.dashboard(),
        activity_api.hourly_metrics(),
        activity_api.recent_logs(),
        return_exceptions=True,
    )
    for key, result in zip(("dashboard", "home_metrics", "recent_logs"), results, strict=True):
        if not isinstance(result, BaseException):
            ctx[key] = result
    for result in results:
        if isinstance(result, BaseException):
            raise result


SCREENS = (
    Screen(
        "dashboard",
        "利用状況",
        dashboard_view,
        load_dashboard,
        group="APIを使う",
        order=30,
        clear_on_load=(
            "dashboard",
            "home_metrics",
            "recent_logs",
            "dashboard_project",
            "dashboard_project_load",
        ),
        purpose="APIの利用状況と直近の呼び出し結果を確認します。",
    ),
)
