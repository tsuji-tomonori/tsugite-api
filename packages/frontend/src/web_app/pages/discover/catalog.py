"""APIカタログ画面の部品とルートを定義する。"""

from actions.catalog import load_catalog
from components.catalog import cards, catalog_results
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
        examples={
            "catalog": lambda: catalog_results(
                {
                    "total": 1,
                    "page": 1,
                    "size": 20,
                    "query": "",
                    "env": "",
                    "tag": "",
                    "available_tags": [],
                    "rows": [{**example.ASSET, "summary": "在庫を確認", "owner": "提供チーム"}],
                },
                inventory=False,
            )
        },
    ),
)
