"""APIカタログ画面の部品とルートを定義する。"""

from actions.catalog import load_catalog
from components.catalog import cards, catalog_guide, catalog_results
from content import guide_examples as example
from routing.screen_registry import Screen

SCREENS = (
    Screen(
        "catalog",
        "APIカタログ",
        cards,
        load_catalog,
        group="APIを探す",
        order=10,
        heading_action=catalog_guide,
        examples={
            "catalog": lambda: catalog_results(
                {
                    "total": 1,
                    "page": 1,
                    "size": 20,
                    "query": "",
                    "env": "",
                    "tag": "",
                    "available_tags": ["在庫管理"],
                    "rows": [{**example.ASSET, "summary": "在庫を確認", "owner": "提供チーム"}],
                },
                inventory=False,
            )
        },
        primary_action="条件に合う商品の詳細を開く。",
        purpose="用途や条件からAPIを検索し、利用したい商品の詳細を開きます。",
    ),
)
