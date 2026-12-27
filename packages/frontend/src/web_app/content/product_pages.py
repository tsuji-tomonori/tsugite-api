"""商品の状態と閲覧者に応じて、表示できる詳細ページと現在地を決める。"""

from typing import Any


def has_usage_conditions(asset: dict[str, Any]) -> bool:
    """公開中の提供環境に一つでも利用条件があれば、詳細とその入口を表示する。"""
    return bool(asset["published"]) and any(
        env in asset.get("offers", {}) for env in asset.get("environments", ())
    )


def product_pages(
    asset: dict[str, Any], me: dict[str, Any], requested: str
) -> tuple[str, dict[str, str]]:
    """直接指定されたページも、利用できるタブと同じ条件で選択する。"""
    pages = {"operations": "API操作"}
    if has_usage_conditions(asset):
        pages["conditions"] = "利用条件"
    if asset.get("releases"):
        pages["releases"] = "変更履歴"
    if asset["owner"] in me["owners"]:
        pages.update(visibility="公開範囲", permissions="操作権限")
    if me["admin"]:
        pages["control"] = "アクセス制御"
    return (requested if requested in pages else "operations"), pages
