"""メトリクス画面の部品とルートを定義する。"""

from components.activity_filters import filter_form
from components.metrics import metrics_result, metrics_view
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import INITIAL_STATE

from .data import load_metrics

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
                    "points": [{"at": "2026-01-01T00:00:00Z", "calls": 2}],
                },
                "calls",
            ),
            "metrics": lambda: filter_form(
                True, INITIAL_STATE["filters"], [example.DIMENSION], {"units": [], "leads": []}
            ),
        },
        clear_on_load=("metrics",),
    ),
)
