"""管理する利用権を個人・共有に分けて表示し、選択した行を取消対象とすることを確かめる。"""

import asyncio
from collections.abc import Callable
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_components import render


def test_managed_grant_rows(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同一商品の共有権と個人権を区別し、それぞれの識別子と版で取消を開始する。"""
    view = portal_module("components.managed_grants")
    access = portal_module("apis.access")
    (screen,) = portal_module("pages.managed_grants").SCREENS
    assert screen.visible({"leads": ["east"]}) and screen.visible({"owners": ["supply"]})
    assert not screen.visible({"projects": ["east"]})
    assert "取り消せる利用権限はありません" in render(view.grants_view)[1].toxml()
    common = {"asset_name": "在庫", "environment": "sandbox", "project_name": "営業"}
    rows: list[dict[str, Any]] = [
        {**common, "id": "a/field/sandbox", "subject": None, "revision": 2},
        {**common, "id": "a/field/sandbox/p", "subject": "p", "holder_name": "田中", "revision": 3},
    ]
    fetch = AsyncMock(return_value=rows)
    monkeypatch.setattr(access.client, "request_rows", fetch)
    asyncio.run(view.load_grants(screen.path))
    fetch.assert_awaited_once_with("/managed-grants")
    actions = []
    monkeypatch.setattr(
        view,
        "btn",
        lambda label, fn, row, op, intent: actions.append(
            (label, fn, row["id"], row["revision"], op, intent)
        ),
    )
    dom = render(view.grants_view)[1]
    first, second = dom.getElementsByTagName("tbody")[0].getElementsByTagName("tr")
    assert "プロジェクト全体" in first.toxml() and "個人 · 田中" in second.toxml()
    assert actions == [
        ("権限を取り消す", view.decide, row["id"], row["revision"], "revoke", "danger") for row in rows
    ]
