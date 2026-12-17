"""提供一覧と詳細の組み合わせを、現在の検索応答と閲覧範囲に制限する。"""

from collections.abc import Callable
from types import ModuleType, SimpleNamespace

import pytest


def test_inventory_pair_requires_current_page_and_scope(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """別の応答、未選択の詳細、および表示範囲が変わった組み合わせを使わない。"""
    inventory = portal_module("routing.inventory_selection")
    subject = {"subject": "provider", "owners": ["warehouse"], "allowed_screens": ["inventory"]}
    location = SimpleNamespace(hash="#/inventory?q=warehouse")
    monkeypatch.setattr(inventory, "window", SimpleNamespace(location=location))
    monkeypatch.setattr(inventory, "route", lambda: location.hash.removeprefix("#/").partition("?")[0])
    rows = [{"id": "stock-a", "name": "在庫 A"}]
    monkeypatch.setattr(inventory, "ctx", {"me": subject, "rows": rows})
    monkeypatch.setattr(inventory, "viewer", lambda: inventory.ctx["me"]["subject"])
    event = SimpleNamespace(ctrlKey=False, metaKey=False, shiftKey=False, altKey=False)
    previous = inventory.begin_inventory_read()
    current = inventory.begin_inventory_read()
    inventory.record_inventory_read(previous, rows)
    assert "inventory_loaded" not in inventory.ctx
    inventory.record_inventory_read(current, rows)
    inventory.choose_inventory_detail("not-in-results", event)
    assert "inventory_target" not in inventory.ctx
    inventory.choose_inventory_detail("stock-a", SimpleNamespace(**{**vars(event), "ctrlKey": True}))
    assert "inventory_target" not in inventory.ctx
    inventory.choose_inventory_detail("stock-a", event)
    location.hash = "#/api/stock-a"
    assert inventory.enter_inventory_detail("api/stock-a", visible=True, same_location=False) == (
        "inventory?q=warehouse"
    )
    inventory.ctx["detail"] = {"id": "stock-b"}
    assert inventory.current_selection() is None
    inventory.ctx["detail"] = {"id": "stock-a"}
    assert inventory.current_selection() is not None
    changes: tuple[dict[str, object], ...] = (
        {"subject": "next-provider"},
        {"owners": ["different-project"]},
        {"allowed_screens": []},
    )
    for update in changes:
        inventory.ctx["me"] = {**subject, **update}
        assert inventory.current_selection() is None
    inventory.ctx["me"] = subject
    inventory.ctx["rows"] = list(rows)
    assert inventory.current_selection() is None
    inventory.ctx["rows"] = rows
    assert inventory.enter_inventory_detail("api/stock-a", visible=True, same_location=False) is None
    assert inventory.current_selection() is None
