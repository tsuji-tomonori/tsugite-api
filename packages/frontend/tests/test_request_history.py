"""利用履歴の利用者境界と保存件数を検証する。"""

import asyncio
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any


def test_personal_history(portal_module: Callable[[str], Any]) -> None:
    """送信中のログアウトや利用者交代で、他人の履歴や固定商品が現れない。"""
    history = portal_module("runtime.request_history")
    data: dict[str, str] = {}
    history.window.localStorage = SimpleNamespace(getItem=data.get, setItem=data.__setitem__)
    history.ctx["me"] = {"subject": "alice"}
    for number in range(32):
        history.remember({"operation": str(number)}, "alice")
    asyncio.run(history.toggle_pin("inventory"))
    assert [row["operation"] for row in history.records("calls")] == [str(n) for n in range(31, 1, -1)]
    history.ctx["me"] = {"subject": "bob"}
    history.remember({"operation": "late"}, "alice")
    assert not history.records("calls") and not history.records("pins")
    history.ctx["me"] = {"subject": "alice"}
    assert history.records("pins") == [{"asset": "inventory"}]
    asyncio.run(history.toggle_pin("inventory"))
    assert not history.records("pins")
