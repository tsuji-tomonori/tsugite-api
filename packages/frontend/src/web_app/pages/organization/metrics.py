"""メトリクス画面の部品とルートを定義する。"""

from __future__ import annotations

from actions.activity import load_dimensions, time_params
from apis import activity as activity_api
from components.activity_filters import filter_form
from components.metrics import metrics_result, metrics_view
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import INITIAL_STATE, ctx


async def load_metrics(_page: str) -> None:
    """指定期間の時系列を取得する。"""
    await load_dimensions()
    params = time_params()
    ctx["metrics"] = await activity_api.metrics({**params, "minutes": ctx["filters"]["minutes"]})


SCREENS = (
    Screen(
        "metrics",
        "メトリクス",
        metrics_view,
        load_metrics,
        group="組織・管理",
        order=70,
        examples={
            "metric-results": lambda: metrics_result(
                {
                    "start": "2026-01-01T00:00:00Z",
                    "end": "2026-01-01T01:00:00Z",
                    "minutes": 60,
                    "points": [
                        {
                            "at": "2026-01-01T00:00:00Z",
                            "calls": 2,
                            "errors": 1,
                            "denied": 0,
                            "max_ms": 75,
                        }
                    ],
                },
                "calls",
            ),
            "metrics": lambda: filter_form(
                True, INITIAL_STATE["filters"], [example.DIMENSION], {"units": [], "leads": []}
            ),
        },
        clear_on_load=("metrics", "monthly_latency"),
        purpose="API呼び出しの件数や応答時間を条件別に集計して確認します。",
    ),
)
