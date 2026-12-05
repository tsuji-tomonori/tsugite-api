"""Quintで許可された画面集合を、メニューと直接遷移によるデータ取得に照合する。"""

import asyncio
from collections.abc import Callable
from dataclasses import replace
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from tests.support.quint import CASES


def test_quint_screen_navigation(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """全画面で権限の兼務を含む各表示パターンを試し、拒否された画面のデータ取得を防ぐ。"""
    registry = portal_module("routing.screen_registry")
    nav = portal_module("routing.portal_navigation")
    entries = registry.screens()
    rows = [states[-1] for name, states in CASES.items() if name.startswith("portalaccess.")]
    assert {path for row in rows for path in row["screens"]["#set"]} == entries.keys()
    axes = dict(rows[0]["axes"]["#map"])
    patterns = {
        frozenset(
            path for row in rows if mask in row["permitted"]["#set"] for path in row["screens"]["#set"]
        )
        for mask in range(1 << len(axes))
    }
    loads = {path: AsyncMock() for path in entries}
    for path, screen in list(entries.items()):
        monkeypatch.setitem(entries, path, replace(screen, load_data=loads[path]))
    monkeypatch.setattr(nav.messages_api, "unread", AsyncMock(return_value={"unread": 0}))
    monkeypatch.setattr(nav.session_api, "me", AsyncMock())
    nav.window.location = SimpleNamespace(hash="")
    nav.ctx["me"] = {"subject": "member"}

    async def replay() -> None:
        for permitted in sorted(patterns, key=sorted):
            user = {
                "subject": "member",
                "allowed_screens": sorted(permitted),
                "metadata_fields": [{"key": "example", "label": "項目", "builtin": False}],
            }
            nav.session_api.me.return_value = user
            menu = {
                registry.resolve(s.path).path for group in registry.menu(user).values() for s in group
            }
            assert menu == {
                path for path in permitted if entries[path].group and not entries[path].personal_menu
            }
            for path, load in loads.items():
                route = path + "example" if path.endswith("/") else path
                nav.window.location.hash = "#/" + route
                load.reset_mock()
                await nav.load()
                if path in permitted:
                    load.assert_awaited_once_with(route)
                else:
                    load.assert_not_awaited()

    asyncio.run(replay())
