"""提供元への問い合わせ画面は同意と現在の選択・権限だけを送る。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import render
from test_required_people_support import content

KEY = "1" * 32
RECEIPT = "2" * 32
ACCOUNT = ("#/provider-inquiries", "synthetic", ("supply",), False)


def test_share_requires_explicit_consent_and_retries_same_receipt(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同意前は送信せず、同一入力の再送が同じ受付番号を使用する。"""
    view = portal_module("actions.provider_inquiries")
    monkeypatch.setattr(view, "view_identity", lambda: ACCOUNT)
    monkeypatch.setattr(
        view, "window", SimpleNamespace(crypto=SimpleNamespace(randomUUID=lambda: RECEIPT))
    )
    checkbox = SimpleNamespace(checked=False)
    monkeypatch.setattr(view, "document", SimpleNamespace(getElementById=lambda _key: checkbox))
    inputs = {"provider-inquiry-title": "合成件名", "provider-inquiry-question": "合成の問い合わせ"}
    monkeypatch.setattr(view, "value", inputs.__getitem__)
    outgoing, move = AsyncMock(), AsyncMock()
    monkeypatch.setattr(view.client, "request_object", outgoing)
    monkeypatch.setattr(view, "go", move)
    form = dict(identity=ACCOUNT, asset=dict(id=KEY, name="合成API", owner="supply"))
    view.ctx["provider_inquiry_form"] = form
    text = content(render(portal_module("components.provider_inquiries").provider_inquiry_create)[1])
    assert "supply の割当担当者" in text and "共有する" in text
    with pytest.raises(view.client.InputError, match="共有を確認"):
        asyncio.run(view.send_provider_inquiry())
    outgoing.assert_not_awaited()
    checkbox.checked = True
    outgoing.side_effect = (
        view.client.ResponseError("合成の応答消失"),
        {"inquiry_id": RECEIPT},
        {"inquiry_id": KEY},
    )
    with pytest.raises(view.client.ResponseError, match="応答消失"):
        asyncio.run(view.send_provider_inquiry())
    asyncio.run(view.send_provider_inquiry())
    args = outgoing.await_args_list
    assert args[0] == args[1]
    assert args[0].args[2]["asset_id"] == KEY and args[0].args[2]["share_with_provider"] is True
    move.assert_awaited_once_with(view.destination("mine", selected=RECEIPT))
    with pytest.raises(view.client.ResponseError, match="同じ受付番号"):
        asyncio.run(view.send_provider_inquiry())
    move.assert_awaited_once()


def test_load_rejects_stale_or_unlisted_receipts(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """権限外の一覧・存在しない受付・他人の後続応答を表示しない。"""
    view = portal_module("actions.provider_inquiries")
    identity = Mock(return_value=ACCOUNT)
    monkeypatch.setattr(view, "view_identity", identity)
    inputs = {"scope": "triage", "offset": "not-an-offset", "selected": RECEIPT}
    monkeypatch.setattr(view, "route_params", lambda: inputs)
    request = AsyncMock(return_value=[{"inquiry_id": KEY}])
    detail = AsyncMock()
    monkeypatch.setattr(view.client, "request_rows", request)
    monkeypatch.setattr(view.client, "request_object", detail)
    asyncio.run(view.load_provider_inquiries("provider-inquiries"))
    request.assert_awaited_once_with("/provider-inquiries?scope=mine&offset=0")
    detail.assert_not_awaited()
    assert view.current_snapshot()["selected"] is None

    inputs.update(scope="assigned", offset="20", selected=KEY)
    detail.side_effect = view.client.ResponseError("担当が解除された", status=404)
    asyncio.run(view.load_provider_inquiries("provider-inquiries"))
    assert view.current_snapshot()["record"] is None
    detail.side_effect = view.client.ResponseError("確認不能", status=503)
    with pytest.raises(view.client.ResponseError, match="確認不能"):
        asyncio.run(view.load_provider_inquiries("provider-inquiries"))
    assert view.current_snapshot() is None

    async def account_changed(_path: str) -> list[dict[str, str]]:
        identity.return_value = ("#/provider-inquiries", "different-user", (), False)
        return [{"inquiry_id": KEY}]

    inputs["selected"] = ""
    request.side_effect = account_changed
    asyncio.run(view.load_provider_inquiries("provider-inquiries"))
    assert view.current_snapshot() is None


def test_actions_require_live_scope_revision_and_explicit_assignment(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """現在の画面と版の組み合わせだけで明示的な担当変更・回答・本人確認を送る。"""
    view = portal_module("actions.provider_inquiries")
    selected = {"inquiry_id": KEY, "revision": 4, "status": "回答待ち", "asset_name": "合成API"}
    info = dict(selected=selected, scope="triage", candidates=[{"subject": "on-duty"}], record=None)
    current = Mock(return_value=info)
    monkeypatch.setattr(view, "current_snapshot", current)
    payload = Mock(return_value="")
    monkeypatch.setattr(view, "value", payload)
    sent, load = AsyncMock(), AsyncMock()
    monkeypatch.setattr(view.client, "api", sent)
    monkeypatch.setattr(view, "load", load)
    with pytest.raises(view.client.InputError, match="読み直して"):
        asyncio.run(view.update_inquiry("assignment", KEY, 3))
    with pytest.raises(view.client.InputError, match="割当解除を選んで"):
        asyncio.run(view.update_inquiry("assignment", KEY, 4))
    sent.assert_not_awaited()
    payload.return_value = "#clear"
    asyncio.run(view.update_inquiry("assignment", KEY, 4))
    sent.assert_awaited_once_with(
        "/provider-inquiries/" + KEY + "/assignment", "PUT", {"revision": 4, "assignee": None}
    )
    load.assert_awaited_once()
    info.update(scope="assigned", record={"title": "合成件名", "question": "合成本文", "answer": None})
    payload.return_value = "合成の回答"
    assert "合成本文" in content(
        render(portal_module("components.provider_inquiries").provider_inquiry_panel, info)[1]
    )
    asyncio.run(view.update_inquiry("reply", KEY, 4))
    sent.assert_awaited_with(
        "/provider-inquiries/" + KEY + "/reply", "PUT", {"revision": 4, "answer": "合成の回答"}
    )
    info["scope"] = "mine"
    with pytest.raises(view.client.InputError, match="許可された受付"):
        asyncio.run(view.update_inquiry("reply", KEY, 4))
    asyncio.run(view.update_inquiry("confirmation", KEY, 4))
    sent.assert_awaited_with("/provider-inquiries/" + KEY + "/confirmation?revision=4", "PUT")
