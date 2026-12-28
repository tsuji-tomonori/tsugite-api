"""明示的に撮影する試験に限り、指定した手順の対象を撮影処理へ渡す。"""

from collections.abc import Callable
from contextvars import ContextVar
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from playwright.sync_api import Locator

RECORDER: ContextVar[Callable[..., None] | None] = ContextVar("guide_video", default=None)


def detail(key: str, target: Locator) -> None:
    """通常の受入試験では要素の検索やスクロールを行わない。"""
    if recorder := RECORDER.get():
        recorder("detail", target, key)
