"""操作の結果に対応する共通ボタンの配色を指定する。"""

from typing import Literal

ButtonIntent = Literal["view", "execute", "danger"]


def button_classes(intent: ButtonIntent) -> str:
    """画面内の表示変更、処理の実行、破壊的な実行を区別する。"""
    return f"btn btn-{intent}"
