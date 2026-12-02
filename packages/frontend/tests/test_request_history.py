"""利用履歴の利用者境界と保存件数を検証する。"""

import asyncio
import json
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

from test_components import render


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


def test_recent_and_favorite_links(portal_module: Callable[[str], Any]) -> None:
    """固定済みの旧データと最近使った商品を分け、利用可能な商品のリンクだけを並べる。"""
    view = portal_module("components.request_history")
    history = portal_module("runtime.request_history")
    view.ctx.update(
        me={"subject": "alice"},
        console_rights=[{"asset_id": key, "asset_name": key} for key in ("old", "a", "b")],
    )
    data = {
        "tsugite:alice:pins": json.dumps([{"asset": "old"}, {"asset": "revoked"}]),
        "tsugite:alice:calls": json.dumps([{"asset": k} for k in ("b", "a", "b", "revoked", None)]),
    }
    history.window.localStorage = SimpleNamespace(getItem=data.get)
    _, dom = render(view.shortcuts)
    favorite, recent = dom.getElementsByTagName("section")
    assert [a.getAttribute("href") for a in favorite.getElementsByTagName("a")] == ["#/console/old"]
    assert [a.getAttribute("href") for a in recent.getElementsByTagName("a")] == [
        "#/console-history",
        "#/console/b",
        "#/console/a",
    ]
    assert not recent.getElementsByTagName("button")
    data.pop("tsugite:alice:calls")
    _, dom = render(view.shortcuts)
    favorite, recent = dom.getElementsByTagName("section")
    assert [a.getAttribute("href") for a in favorite.getElementsByTagName("a")] == ["#/console/old"]
    assert [a.getAttribute("href") for a in recent.getElementsByTagName("a")] == ["#/console-history"]
    assert "実行したAPIがここに表示されます。" in recent.toxml()
    data.clear()
    _, dom = render(view.shortcuts)
    assert len(dom.getElementsByTagName("section")) == 1
    assert dom.getElementsByTagName("a")[0].getAttribute("href") == "#/console-history"
