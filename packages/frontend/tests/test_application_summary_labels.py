"""申請の承認経路は公開設定から表示し、未知の担当を断定しないことを確認する。"""

from collections.abc import Callable
from types import ModuleType


def test_application_summary_does_not_infer_a_reviewer(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """自動承認の表示を保ち、条件付き経路と商品共通ルールは実担当を断定しない。"""
    rows = portal_module("components.application").summary_values
    for offer, text in (
        ({"route": "auto"}, "申請条件を満たせば自動承認"),
        ({"route": "flow"}, "商品に設定された経路（適用される段階は申請後に確認）"),
        ({}, "商品共通の承認ルール（実際の状態は申請後に確認）"),
    ):
        asset = {"name": "テスト商品", "offers": {"sandbox": offer}}
        assert rows(asset, "personal", True, "sandbox", "personal")[-1] == ("approval", "承認経路", text)
