"""停止確認の画面操作と、対象版・確定理由だけを送る境界を検証する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import elements, render


def test_asset_stop_dialog_does_not_open_close_or_send_while_busy(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """操作中の二重送信を止め、通常時は空の理由へフォーカスする。"""
    view = portal_module("components.listing_detail")
    modal, reason = Mock(), Mock()
    nodes = {"asset-stop-dialog": modal, "stop-reason": reason}
    monkeypatch.setattr(view, "document", SimpleNamespace(getElementById=nodes.__getitem__))
    dispatch = Mock()
    action = Mock(return_value=dispatch)
    monkeypatch.setattr(view, "action", action)
    asset = {"id": "a-version", "name": "合成配送追跡", "spec": {"info": {"version": "1.0.0"}}}
    page, dom = render(view.api_stop_dialog, asset)
    node = elements(dom)["asset-stop-dialog"]
    assert node.tagName == "dialog" and not node.hasAttribute("open")
    assert "API仕様の版：1.0.0" in node.toxml()
    listeners = {
        (event, callback.__name__): callback
        for tag in page.refs.values()
        for _, event, callback in tag._added_event_listeners
    }
    show, cancel, submit = (
        listeners[key] for key in (("click", "show"), ("cancel", "cancel"), ("submit", "submit"))
    )
    view.ctx["busy"] = True
    event = Mock()
    for callback in (show, cancel, submit):
        callback(event)
    assert not modal.showModal.called and not modal.close.called, "[asset-stop-busy]"
    reason.focus.assert_not_called()
    action.assert_not_called()
    assert event.preventDefault.call_count == 2

    view.ctx["busy"] = False
    show(event)
    modal.showModal.assert_called_once_with()
    reason.focus.assert_called_once_with()
    cancel(event)
    modal.close.assert_called_once_with()
    action.assert_not_called()
    submit(event)
    action.assert_called_once_with(view.stop_confirmed_api, asset)
    dispatch.assert_called_once_with(event)
    missing = render(view.api_stop_dialog, {**asset, "spec": None})[1]
    assert "API仕様の版：" not in missing.toxml()


def test_asset_stop_action_requires_reason_and_preserves_failure(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """空白の理由で書き込まず、失敗時に成功を表示せず、確定時は選んだ版と理由だけを送る。"""
    actions = portal_module("actions.listing_detail")
    client = portal_module("apis.client")
    wire, load = AsyncMock(), AsyncMock()
    monkeypatch.setattr(client, "api", wire)
    monkeypatch.setattr(actions, "load", load)
    selected = {"id": "a-version", "name": "合成配送追跡", "suspended": False}
    actions.ctx.update(message="", stop_reason_result=("asset", "the-other-version"))
    inputs = {"stop-reason": "   "}
    monkeypatch.setattr(portal_module("actions.stop_reason"), "value", lambda key: inputs[key].strip())
    with pytest.raises(client.FieldError):
        asyncio.run(actions.stop_confirmed_api(selected))
    wire.assert_not_awaited()
    load.assert_not_awaited()

    inputs["stop-reason"] = "限定の合成理由"
    wire.side_effect = RuntimeError("通信が失敗")
    with pytest.raises(RuntimeError, match="通信が失敗"):
        asyncio.run(actions.stop_confirmed_api(selected))
    assert actions.ctx["message"] == ""
    assert actions.ctx["stop_reason_result"] == ("asset", "the-other-version")
    load.assert_not_awaited()
    wire.assert_awaited_once_with(
        "/apis/a-version/suspension?suspended=true", "PUT", {"stop_reason": "限定の合成理由"}
    )

    wire.reset_mock(side_effect=True)
    asyncio.run(actions.stop_confirmed_api(selected))
    wire.assert_awaited_once_with(
        "/apis/a-version/suspension?suspended=true", "PUT", {"stop_reason": "限定の合成理由"}
    )
    load.assert_awaited_once()
    assert "stop_reason_result" not in actions.ctx
    assert actions.ctx["message"] == "APIへのアクセスを一時停止しました"
