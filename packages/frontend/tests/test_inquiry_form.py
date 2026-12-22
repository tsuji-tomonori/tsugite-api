"""問い合わせの入力と送受信を検証する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest


def test_retry_reuses_pending_inquiry_id(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """応答を受け取れずに再送しても受付番号を再利用し、次の新規送信には別の番号を使う。"""
    form = portal_module("apis.messages")
    uuid = Mock(side_effect=["first", "second", "third"])
    monkeypatch.setattr(form.window, "crypto", SimpleNamespace(randomUUID=uuid), raising=False)
    api = AsyncMock(
        side_effect=[
            OSError("通信失敗"),
            {},
            {"inquiry_id": "unrelated"},
            {"inquiry_id": "first"},
            {"inquiry_id": "second"},
        ]
    )
    monkeypatch.setattr(portal_module("apis.client"), "api", api)
    state = {"contact_text": "利用方法について"}
    question = state["contact_text"]
    with pytest.raises(OSError, match="通信失敗"):
        asyncio.run(form.post_inquiry(state, question))
    assert state["contact_text"] == question
    for _ in range(2):
        with pytest.raises(form.client.ResponseError, match="受付番号を確認できませんでした"):
            asyncio.run(form.post_inquiry(state, question))
        assert (state["contact_text"], state["inquiry_id"]) == (question, "first"), (
            "[inquiry-retry-kept]"
        )
    assert asyncio.run(form.post_inquiry(state, question)) == "first"
    assert state["contact_text"] == ""
    assert asyncio.run(form.post_inquiry(state, question)) == "second"
    assert [call.args for call in api.await_args_list] == [
        ("/inquiries", "POST", {"inquiry_id": key, "question": question})
        for key in ("first", "first", "first", "first", "second")
    ]


def test_invalid_question_is_not_submitted(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """短すぎる本文と文字数の上限を超えた本文は運営へ送信しない。"""
    form = portal_module("apis.messages")
    api = AsyncMock()
    monkeypatch.setattr(portal_module("apis.client"), "api", api)
    for question in ("", "問", "問" * 2001):
        with pytest.raises(form.client.InputError, match="2〜2000文字"):
            asyncio.run(form.post_inquiry({}, question))
    api.assert_not_awaited()


def test_inquiries_page_shows_receipt_and_latest_tickets(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """自分の履歴の2ページ目から送信すると、受付番号と先頭ページの新しい問い合わせが表示される。"""
    from unittest.mock import patch
    from xml.dom.minidom import Document

    from puepy import Page
    from puepy.core import Tag

    screen = portal_module("components.inquiries")
    screen.ctx.update(me={"subject": "synthetic-admin", "admin": True}, inquiry_offset=20)
    actions = portal_module("actions.inquiries")
    monkeypatch.setattr(actions.window, "location", SimpleNamespace(hash="#/inquiries"), raising=False)

    class InquiryPage(Page):
        def populate(self) -> None:
            screen.inquiries()

    def visible_text() -> list[str]:
        page = InquiryPage()
        with page:
            page.generate_children()
        with patch.object(Tag, "document", Document()):
            elements = page.render().getElementsByTagName("*")
            return [
                node.data for el in elements for node in el.childNodes if node.nodeType == node.TEXT_NODE
            ]

    assert "新しい問い合わせ" in visible_text()
    from test_components import render

    creation = portal_module("pages.tasks.inquiry_create")
    form = render(creation.inquiry_create)[1]
    assert form.getElementsByTagName("textarea")
    monkeypatch.setattr(actions, "go", actions.load_inquiries)
    question = "利用手順について"
    record = {"inquiry_id": "abc", "question": question, "answer": None}
    api = AsyncMock(side_effect=[record, [record]])
    monkeypatch.setattr(portal_module("apis.client"), "api", api)
    monkeypatch.setattr(portal_module("actions.inquiries"), "value", lambda name: question)
    window = portal_module("apis.messages").window
    monkeypatch.setattr(window, "crypto", SimpleNamespace(randomUUID=lambda: "abc"), raising=False)
    asyncio.run(portal_module("actions.inquiries").submit_inquiry())
    assert api.await_args_list[-1].args == ("/inquiries?incoming=false&offset=0&numbered=true",)
    result = visible_text()
    assert "問い合わせを受け付けました。受付番号 abc" in result and "回答待ち" in result
    assert question in result
    screen.ctx["inquiry_incoming"] = True
    inbox = visible_text()
    assert "問い合わせを送信" not in inbox and "回答を送信" in inbox


def test_inquiry_view_discards_late_same_page_response(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同じURLで待ち始めた古い応答や失敗後の一覧を再表示しない。"""
    actions = portal_module("actions.inquiries")
    monkeypatch.setattr(
        actions.window,
        "location",
        SimpleNamespace(hash="#/inquiries?scope=mine&offset=0"),
        raising=False,
    )
    actions.ctx.update(me={"subject": "synthetic-member", "admin": False})
    newest: list[dict[str, str | bool]] = [{"inquiry_id": "2" * 32, "own": True}]
    old: list[dict[str, str | bool]] = [{"inquiry_id": "1" * 32, "own": True}]

    async def exercise() -> None:
        started, released = asyncio.Event(), asyncio.Event()

        async def stale() -> list[dict[str, str | bool]]:
            started.set()
            await released.wait()
            return old

        async def response(_params: object) -> list[dict[str, str | bool]]:
            if not started.is_set():
                return await stale()
            return newest

        monkeypatch.setattr(actions.messages_api, "inquiries", response)
        first = asyncio.create_task(actions.load_inquiries("inquiries"))
        await started.wait()
        try:
            await actions.load_inquiries("inquiries")
            assert actions.visible_inquiry_rows() == newest
        finally:
            released.set()
            await first
        assert actions.visible_inquiry_rows() == newest, "[inquiry-late-same-page]"
        monkeypatch.setattr(
            actions.messages_api,
            "inquiries",
            AsyncMock(side_effect=actions.client.ResponseError("取得失敗")),
        )
        with pytest.raises(actions.client.ResponseError, match="取得失敗"):
            await actions.load_inquiries("inquiries")
        assert actions.visible_inquiry_rows() is None
        actions.ctx["me"] = {}
        assert actions.visible_inquiry_rows() is None

    asyncio.run(exercise())
