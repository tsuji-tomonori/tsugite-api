"""提供者とリーダーが行う操作範囲・有効期間の設定を、画面上の選択から公開APIへの保存まで検証する。"""

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_people_support import Buttons, Module, content, member, person


@pytest.mark.parametrize(
    ("previous", "selected", "inherit", "expected"),
    [
        pytest.param(
            {},
            {0},
            False,
            ["GET /items"],
            id="read-only",
            marks=pytest.mark.case_detail("個別制限を設け、参照操作だけを保存する"),
        ),
        pytest.param(
            {"anna": ["GET /items"]},
            set(),
            False,
            [],
            id="clear-all",
            marks=pytest.mark.case_detail("選択をすべて外して保存すると個別許可は0件になる"),
        ),
        pytest.param(
            {"anna": []},
            set(),
            True,
            None,
            id="inherit",
            marks=pytest.mark.case_detail("個別設定を解除して利用申請の許可範囲を継承する"),
        ),
    ],
)
def test_person_operation_policy(
    portal_module: Module,
    monkeypatch: pytest.MonkeyPatch,
    previous: dict[str, list[str]],
    selected: set[int],
    inherit: bool,
    expected: list[str] | None,
) -> None:
    """対象者を選んで許可操作の保存または継承を選ぶと、該当する利用者とAPIに変更を適用する。"""
    view = portal_module("components.operation_views")
    api = portal_module("apis.products")
    ctrl = portal_module("components.controls")
    buttons = Buttons(ctrl)
    state = {
        "me": member(provider=True),
        "op_policy": {
            "operations": ["GET /items", "POST /items"],
            "members": [person("anna", "香織", "kaori@example.test")],
            "permissions": previous,
        },
    }
    asset = {"id": "stock", "owner": "supply", "name": "在庫照会"}

    def element(name: str) -> Any:
        if name == "op-person":
            return SimpleNamespace(value="anna")
        return SimpleNamespace(checked=any(name == f"op-allow-{i}" for i in selected))

    monkeypatch.setattr(view, "document", SimpleNamespace(getElementById=element))
    save = AsyncMock(return_value={})
    monkeypatch.setattr(api, "save_operations", save)
    reload = AsyncMock()
    render(view.provider_view, asset, state, ctrl.field, buttons, reload)
    buttons.click("権限を表示")
    dom = render(view.provider_view, asset, state, ctrl.field, buttons, reload)[1]
    assert "香織" in content(dom) and "GET /items" in content(dom) and "POST /items" in content(dom)
    buttons.click("個別設定を解除して継承" if inherit else "選んだ操作を保存")
    save.assert_awaited_once_with("stock", {"subject": "anna", "operations": expected})


@pytest.mark.parametrize(
    ("before", "choice", "expected"),
    [
        pytest.param(
            None,
            "19",
            19,
            id="shorter",
            marks=pytest.mark.case_detail("上位から継承していた有効期間に19分の上限を設定する"),
        ),
        pytest.param(
            25,
            "",
            None,
            id="inherit",
            marks=pytest.mark.case_detail("個別上限を空欄に戻し上位組織の上限を継承する"),
        ),
    ],
)
def test_project_token_limit(
    portal_module: Module,
    monkeypatch: pytest.MonkeyPatch,
    before: int | None,
    choice: str,
    expected: int | None,
) -> None:
    """プロジェクトのトークン上限を開き、上位上限を確認して個別上限の設定・解除ができる。"""
    view = portal_module("components.credential_views")
    ctrl = portal_module("components.controls")
    api = portal_module("apis.access")
    controls = Buttons(ctrl)
    state = {"me": member(admin=True)}
    reload = AsyncMock()
    limits = AsyncMock(return_value={"max_minutes": before, "inherited_minutes": 40})
    save = AsyncMock(return_value={"max_minutes": expected, "inherited_minutes": 40})
    monkeypatch.setattr(api, "limits", limits)
    monkeypatch.setattr(api, "save_limits", save)
    monkeypatch.setattr(view, "val", lambda key: choice)

    def draw() -> None:
        view.limit_view(state, ctrl.field, controls, reload, kind="project", identifier="stock")

    render(draw)
    controls.click("アクセストークンの上限を設定")
    dom = render(draw)[1]
    assert "40分" in content(dom)
    controls.click("有効期限の上限を保存")
    assert limits.await_args is not None and save.await_args is not None
    endpoint = limits.await_args.args[0]
    assert "stock" in endpoint and "project" in endpoint
    save.assert_awaited_once_with(endpoint, {"max_minutes": expected})


def test_scoped_operation_panel_keeps_scope_and_rejects_stale_selection(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """保存前に画面の本人と範囲を照合し、後着した結果を別利用者へ渡さない。"""
    view = portal_module("components.operation_views")
    products = portal_module("apis.products")
    controls = portal_module("components.controls")
    who = "owner"
    env = {"project": "one", "environment": "production"}
    base = {
        "operations": ["GET /items", "POST /items"],
        "members": [person("anna", "香織", "kaori@example.test")],
        "permissions": {"former": []},
        "shared_scopes": [
            env,
            {"project": "two", "environment": "production"},
            {"project": "test-only", "environment": "sandbox"},
        ],
    }
    narrowed = {**base, "permissions": {"anna": ["GET /items"]}}
    state: dict[str, Any] = {
        "me": {"subject": "owner", "scoped_write_available": True},
        "op_policy": base,
    }
    asset = {"id": "stock", "owner": "supply", "name": "在庫照会"}
    elements = {
        "op-scope": SimpleNamespace(value="not-approved"),
        "op-person": SimpleNamespace(value="anna"),
        "op-allow-0": SimpleNamespace(checked=False),
        "op-allow-1": SimpleNamespace(checked=True),
    }
    monkeypatch.setattr(view, "route", lambda: "api/stock")
    monkeypatch.setattr(view, "viewer", lambda: who)
    monkeypatch.setattr(view, "document", SimpleNamespace(getElementById=elements.__getitem__))
    refreshed = AsyncMock(return_value=narrowed)
    saved = AsyncMock()
    monkeypatch.setattr(products, "operations", refreshed)
    monkeypatch.setattr(products, "save_operations", saved)
    key_callbacks: dict[str, Any] = {}
    draw_button = view.t.button

    def capture_button(name: str, *args: Any, **kwargs: Any) -> Any:
        if handler := kwargs.get("on_click"):
            key_callbacks[name] = handler
        return draw_button(name, *args, **kwargs)

    monkeypatch.setattr(view.t, "button", capture_button)
    buttons = Buttons(controls)
    reload = AsyncMock()

    def paint() -> Any:
        buttons.callbacks.clear()
        return render(view.provider_view, asset, state, controls.field, buttons, reload)[1]

    paint()
    with pytest.raises(view.client.InputError, match="承認済みの共有利用先"):
        buttons.click("範囲の権限を開く")
    refreshed.assert_not_awaited()
    elements["op-scope"].value = "one/production"
    paint()
    buttons.click("範囲の権限を開く")
    refreshed.assert_awaited_once_with("stock", env)
    paint()
    buttons.click("権限を表示")
    dom = paint()
    assert [x.firstChild.data for x in dom.getElementsByTagName("li")] == ["one", "two"]
    assert "選択中：one · 本番" in content(dom)
    key_callbacks["参照だけを選ぶ"](None)
    assert elements["op-allow-0"].checked and not elements["op-allow-1"].checked
    key_callbacks["すべて外す"](None)
    assert not any(elements[key].checked for key in ("op-allow-0", "op-allow-1"))
    elements["op-allow-0"].checked = True

    elements["op-person"].value = "different"
    with pytest.raises(view.client.InputError, match="利用者を選び直した"):
        buttons.click("選んだ操作を保存")
    elements["op-person"].value = "anna"
    elements["op-scope"].value = "two/production"
    with pytest.raises(view.client.InputError, match="適用範囲を選び直した"):
        buttons.click("選んだ操作を保存")
    elements["op-scope"].value = "one/production"
    state["me"]["scoped_write_available"] = False
    with pytest.raises(view.client.InputError, match="互換版の確認後"):
        buttons.click("選んだ操作を保存")
    saved.assert_not_awaited()
    readonly = paint()
    assert "保存済みの許可操作：GET /items" in content(readonly)
    assert "選んだ操作を保存" not in buttons.callbacks

    state["me"]["scoped_write_available"] = True
    paint()
    buttons.click("選んだ操作を保存")
    saved.assert_awaited_once_with("stock", {"subject": "anna", "operations": ["GET /items"], **env})
    assert state["scoped_operation_view"][2] is narrowed

    async def leave(*_args: Any) -> dict[str, Any]:
        nonlocal who
        who = "next-owner"
        return {**narrowed, "permissions": {"anna": []}}

    refreshed.side_effect = leave
    paint()
    buttons.click("個別設定を解除して継承")
    assert state["scoped_operation_view"][2] is narrowed
    assert state["scoped_operation_view"][0][1] == "owner"
    assert "選択中：one · 本番" not in content(paint())
    who = "owner"
    refreshed.side_effect = None
    elements["op-scope"].value = ""
    paint()
    buttons.click("範囲の権限を開く")
    assert state["scoped_operation_view"][1] == ""
