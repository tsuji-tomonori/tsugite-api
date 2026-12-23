"""提供者の上限確認には選んだ所属の同じ商品で確認できる数値だけを使う。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_people_support import Buttons


def test_project_lifetime_preview_only_compares_exact_product(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """同じ商品にだけ環境の上限を合成し、他商品の値や未確認の上限を適用しない。"""
    effective_project_lifetime = portal_module("components.product_views").effective_project_lifetime
    options = {
        "assets": [{"id": "other", "max_minutes": 5}, {"id": "chosen", "max_minutes": 25}],
        "limits": [{"minutes": 50}, {"minutes": 40}],
    }
    assert effective_project_lifetime(options, "chosen", "30") == (40, 25)
    assert effective_project_lifetime(options, "chosen", "15") == (40, 15)
    assert effective_project_lifetime(options, "chosen", "") == (40, 25)
    assert effective_project_lifetime(options, "missing", "30") is None
    assert effective_project_lifetime(options, "", "30") == (40, 30)
    known_default = {"assets": [{"id": "chosen", "max_minutes": 60}], "limits": []}
    assert effective_project_lifetime(known_default, "chosen", "30") == (60, 30)


def test_environment_lifetime_preview_ignores_unrelated_and_stale_results(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """本人・同一商品・同じ入力の試算だけを表示し、離脱後の結果を破棄する。"""
    view = portal_module("components.product_views")
    buttons = Buttons(portal_module("components.controls"))
    state: dict[str, bool] = {}
    monkeypatch.setattr(view, "btn", buttons)
    monkeypatch.setattr(view, "ctx", state)
    now = {"offer-preview-project": "not-mine", "offer-token-lifetime": "30"}
    panel = SimpleNamespace(textContent="", isConnected=True)
    monkeypatch.setattr(view, "value", now.__getitem__)
    monkeypatch.setattr(view, "document", SimpleNamespace(getElementById=lambda _: panel))
    data = {"assets": [{"id": "chosen", "max_minutes": 45}], "limits": [{"minutes": 60}]}
    options = AsyncMock(return_value=data)
    monkeypatch.setattr(view.access_api, "options", options)
    units = [{"id": "own", "name": "本人のプロジェクト"}, {"id": "not-mine", "name": "対象外"}]
    render(view.project_lifetime_preview, "offer", "chosen", units, [])
    assert not buttons.callbacks
    render(view.project_lifetime_preview, "offer", "chosen", units, ["own"])
    run = buttons.callbacks["適用する上限を確認"]
    asyncio.run(run())
    options.assert_not_awaited()
    assert "自身のプロジェクトを選んで" in panel.textContent

    now["offer-preview-project"] = "own"
    asyncio.run(run())
    options.assert_awaited_once_with("own")
    assert panel.textContent == "所属先の上限：60分。適用する上限：30分。"
    assert state["keep_form"]

    options.return_value = {"assets": [{"id": "other", "max_minutes": 2}], "limits": data["limits"]}
    asyncio.run(run())
    assert "未確認です" in panel.textContent

    async def delayed(project: str) -> dict[str, object]:
        assert project == "own"
        now["offer-token-lifetime"] = "40"
        return data

    options.side_effect = delayed
    asyncio.run(run())
    assert "もう一度確認" in panel.textContent
    panel.isConnected = False
    asyncio.run(run())
    assert panel.textContent == "上限を確認しています。"
