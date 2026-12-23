"""新規の範囲別設定の本番書き込みを、互換版の段階配備まで止める。"""

import os
import re

from app.core.config import local_demo
from fastapi import HTTPException


def scoped_write_available() -> bool:
    """現在の実行版で新しい範囲別設定を保存できる場合だけ真を返す。"""
    if local_demo():
        return True
    floor = os.getenv("TSUGITE_SCOPE_WRITE_FLOOR", "")
    version = os.getenv("AWS_LAMBDA_FUNCTION_VERSION", "")
    decimal = r"[1-9][0-9]{0,19}"
    return bool(
        re.fullmatch(decimal, floor) and re.fullmatch(decimal, version) and int(floor) <= int(version)
    )


def require_scoped_write_release() -> None:
    """既存設定は対象外とし、必要な公開版の証拠がない新規設定を拒否する。"""
    if not scoped_write_available():
        raise HTTPException(503, "範囲別設定の書き込みは互換版の確認後に有効になります")
