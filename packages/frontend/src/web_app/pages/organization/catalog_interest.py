"""商品の閲覧とチャット検索の集計・明細を表示する。"""

from __future__ import annotations

from components.catalog_interest import interest_view, load_interest
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "catalog-interest",
        "商品利用状況",
        interest_view,
        load_interest,
        group="組織・管理",
        order=71,
        clear_on_load=("interest_report",),
        purpose="商品別の閲覧状況とチャット検索の質問を確認します。",
    ),
)
