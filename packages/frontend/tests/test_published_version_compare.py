"""異なる商品や状態を公開版の比較として表示しない。"""

import asyncio
from collections.abc import Callable, Coroutine
from copy import deepcopy
from types import ModuleType
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_product_views import visible

Module = Callable[[str], ModuleType]


def assets() -> tuple[dict[str, Any], dict[str, Any]]:
    common: dict[str, Any] = {
        "owner": "supply",
        "name": "合成在庫",
        "version_root": "first",
        "published": True,
        "environments": ["sandbox"],
        "retirements": {},
        "revision": 1,
        "spec": {"paths": {"/items": {"get": {}}}},
    }
    first = deepcopy(common)
    first.update(
        id="first",
        releases=[
            {
                "api_version": "1.0",
                "openapi": "3.1.0",
                "published_at": "2026-12-01T00:00:00Z",
                "note": "最初の公開",
            }
        ],
    )
    second = deepcopy(common)
    second.update(
        id="second",
        releases=[
            {
                "api_version": "2.0",
                "openapi": "3.1.0",
                "published_at": "2026-12-02T00:00:00Z",
                "note": "",
            }
        ],
    )
    return first, second


def test_version_compare_scope_checks_identity_ownership_release_and_environment(
    portal_module: Module,
) -> None:
    """同一提供元・商品・環境で、現在公開中の別版だけを比較できる。"""
    module = portal_module("components.published_version_compare")
    old, new = assets()
    assert module.compare_scope(old, new) == ("sandbox",)
    for rejected in (
        {**new, "id": old["id"]},
        {**new, "version_root": "another"},
        {**new, "owner": "another"},
        {**new, "published": False},
        {**new, "suspended": True},
        {**new, "releases": []},
        {**new, "releases": old["releases"]},
        {**new, "releases": [{**new["releases"][0], "api_version": "1.0"}]},
        {**new, "environments": ["production"]},
        {**new, "retirements": {"sandbox": {}}},
    ):
        assert module.compare_scope(old, rejected) == (), "[published-version-same-family]"
    for rejected in (
        {**old, "version_root": None},
        {**old, "published": False},
        {**old, "releases": []},
        {**old, "retirements": {"sandbox": {}}},
    ):
        assert module.compare_scope(rejected, new) == ()


def test_version_compare_uses_actual_definition_values_and_release_metadata(
    portal_module: Module,
) -> None:
    """実定義から変更・追加・削除を区別し、公開記録に存在する版と説明を表示する。"""
    module = portal_module("components.published_version_compare")
    old, new = assets()
    old["spec"]["paths"]["/old"] = {"get": {}}
    new["spec"]["paths"]["/items"]["parameters"] = [{"in": "query", "name": "warehouse"}]
    new["spec"]["paths"]["/new"] = {"get": {}}
    new["spec"]["paths"]["/invalid"] = None
    new["spec"]["components"] = {"schemas": {"Stock": {"type": "object"}}}
    table = render(module.compare_table, old, new, ("sandbox",))[1]
    output = visible(table)
    for part in (
        "1.0",
        "2.0",
        "2026-12-01",
        "2026-12-02",
        "3.1.0",
        "最初の公開",
        "記録なし",
        "追加：GET /new",
        "変更：GET /items",
        "削除：GET /old",
        "追加：Stock",
    ):
        assert part in output
    assert "差分なし" in visible(render(module.compare_table, old, old, ("sandbox",))[1])
    assert table.getElementsByTagName("a")[0].getAttribute("href") == "#/version-retirement/first"


def test_version_compare_reads_only_matching_live_inventory_selection(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """現在の提供一覧と本人に限定し、選び直し・権限離脱後のデータを描かない。"""
    module: ModuleType = portal_module("components.published_version_compare")
    inventory = portal_module("routing.inventory_selection")
    state = portal_module("runtime.portal_ui").ctx
    old, new = assets()
    other = {**new, "id": "other", "owner": "outside"}
    draft = {**new, "id": "third", "published": False}
    scope = ("provider", frozenset({"supply"}))
    selected = inventory.InventorySelection(
        "api/first", inventory.InventoryPage(scope, "#/inventory", [old, new, other, draft])
    )
    monkeypatch.setattr(module, "current_selection", lambda: selected)
    monkeypatch.setattr(module, "viewer", lambda: "provider")
    assert set(module.listed_candidates(old)) == {"second"}
    calls: list[Callable[[], Coroutine[Any, Any, None]]] = []

    def callback(_label: str, fn: Callable[[], Coroutine[Any, Any, None]], **_options: Any) -> None:
        calls.append(fn)

    state["detail"] = old
    monkeypatch.setattr(module, "btn", callback)
    monkeypatch.setattr(module, "value", lambda _field: "other")
    render(module.version_compare, old)
    assert len(calls) == 1
    run = calls[0]
    with pytest.raises(module.client.InputError, match="提供一覧"):
        asyncio.run(run())
    query = AsyncMock(side_effect={"first": old, "second": new}.__getitem__)
    monkeypatch.setattr(module, "value", lambda _field: "second")
    monkeypatch.setattr(module.products, "asset", query)
    asyncio.run(run())
    assert query.await_count == 2
    assert "2.0" in visible(render(module.version_compare, old)[1])
    monkeypatch.setattr(module, "viewer", lambda: "new-session")
    assert "2.0" not in visible(render(module.version_compare, old)[1])
    monkeypatch.setattr(module, "current_selection", lambda: None)
    assert not module.listed_candidates(old)
    assert "published_version_comparison" not in state
