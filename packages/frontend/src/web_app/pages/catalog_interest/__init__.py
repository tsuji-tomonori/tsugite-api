"""商品の閲覧とチャット検索の集計・明細を表示する。"""

from __future__ import annotations

from typing import Any

from components.catalog_interest import interest_view, load_interest
from routing.screen_registry import Screen


def visible(user: dict[str, Any]) -> bool:
    """閲覧できる組織がある利用者にメニューを表示する。"""
    return bool(user.get("can_view_interest"))


SCREENS = (
    Screen(
        "catalog-interest",
        "商品利用状況",
        interest_view,
        load_interest,
        group="組織・管理",
        order=71,
        visible=visible,
        clear_on_load=("interest_report",),
    ),
)
