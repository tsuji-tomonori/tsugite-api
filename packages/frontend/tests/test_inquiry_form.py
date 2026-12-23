"""問い合わせの入力と送受信を検証する。"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock
from urllib.parse import urlencode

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
    monkeypatch.setattr(
        portal_module("actions.inquiries"),
        "value",
        lambda name: question if name == "inquiry-question" else "",
    )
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


@pytest.mark.parametrize(
    ("admin", "scope", "raw_offset", "server_incoming", "server_offset"),
    [
        pytest.param(
            True,
            "mine",
            "39",
            "false",
            20,
            id="mine-rounds-to-page",
            marks=pytest.mark.case_detail("本人の表示位置をページ境界に補正する"),
        ),
        pytest.param(
            True,
            "mine",
            "４０",
            "false",
            0,
            id="non-ascii-offset",
            marks=pytest.mark.case_detail("全角のページ指定を採用しない"),
        ),
        pytest.param(
            True,
            "mine",
            "forty",
            "false",
            0,
            id="non-numeric-offset",
            marks=pytest.mark.case_detail("数値でないページ指定を採用しない"),
        ),
        pytest.param(
            True,
            "mine",
            "999999999",
            "false",
            0,
            id="oversized-offset",
            marks=pytest.mark.case_detail("過大な桁数のページ指定を採用しない"),
        ),
        pytest.param(
            True,
            "incoming",
            "60",
            "true",
            40,
            id="legacy-incoming",
            marks=pytest.mark.case_detail("運営あては従来の一覧位置から読み込む"),
        ),
        pytest.param(
            False,
            "incoming",
            "60",
            "false",
            40,
            id="non-admin-incoming",
            marks=pytest.mark.case_detail("管理者ではない利用者の運営あて指定を採用しない"),
        ),
    ],
)
def test_inquiry_view_page_and_scope(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    admin: bool,
    scope: str,
    raw_offset: str,
    server_incoming: str,
    server_offset: int,
) -> None:
    """表示対象とページを確定し、不正なページや権限外の指定を送信しない。"""
    actions = portal_module("actions.inquiries")
    args = urlencode({"scope": scope, "offset": raw_offset})
    monkeypatch.setattr(
        actions.window, "location", SimpleNamespace(hash="#/inquiries?" + args), raising=False
    )
    actions.ctx.update(me={"subject": "synthetic-member", "admin": admin}, inquiry_offset=40)
    request = AsyncMock(return_value=[])
    monkeypatch.setattr(actions.messages_api, "inquiries", request)
    asyncio.run(actions.load_inquiries("inquiries"))
    request.assert_awaited_once_with(
        {"incoming": server_incoming, "offset": server_offset, "numbered": "true"}
    )
    assert actions.visible_inquiry_rows() == []
    route = AsyncMock()
    reload_list = AsyncMock()
    monkeypatch.setattr(actions, "go", route)
    monkeypatch.setattr(actions, "load", reload_list)
    is_incoming = server_incoming == "true"
    asyncio.run(actions.inquiry_page(not is_incoming, 60))
    route.assert_not_awaited()
    reload_list.assert_not_awaited()
    asyncio.run(actions.inquiry_page(is_incoming, 60))
    if is_incoming:
        assert actions.ctx["inquiry_offset"] == 60
        reload_list.assert_awaited_once()
        route.assert_not_awaited()
    else:
        route.assert_awaited_once_with("inquiries?scope=mine&offset=60")
        reload_list.assert_not_awaited()


def test_inquiry_view_late_error_does_not_replace_another_page(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """移動前の失敗を表示せず、現在の本人と役割の行だけを採用する。"""
    actions = portal_module("actions.inquiries")
    location = SimpleNamespace(hash="#/inquiries?scope=mine&offset=0")
    monkeypatch.setattr(actions.window, "location", location, raising=False)
    actions.ctx.update(me={"subject": "synthetic-member", "admin": False})
    rows: list[dict[str, str | bool]] = [{"inquiry_id": "2" * 32, "own": True}]

    async def exercise() -> None:
        sent, release = asyncio.Event(), asyncio.Event()

        async def fetch(params: dict[str, object]) -> list[dict[str, str | bool]]:
            if params["offset"] == 0:
                sent.set()
                await release.wait()
                raise actions.client.ResponseError("前のページは取得に失敗")
            assert params["offset"] == 20
            return rows

        request = AsyncMock(side_effect=fetch)
        monkeypatch.setattr(actions.messages_api, "inquiries", request)
        old = asyncio.create_task(actions.load_inquiries("inquiries"))
        await sent.wait()
        try:
            location.hash = "#/inquiries?scope=mine&offset=20"
            await actions.load_inquiries("inquiries")
            assert actions.visible_inquiry_rows() == rows
        finally:
            release.set()
            await old
        assert actions.visible_inquiry_rows() == rows
        actions.ctx["me"] = {"subject": "synthetic-other", "admin": False}
        assert actions.visible_inquiry_rows() is None
        request.reset_mock()
        actions.ctx["me"] = {"subject": "synthetic-member", "admin": "true"}
        with pytest.raises(actions.client.InputError, match="表示対象を確認できません"):
            await actions.load_inquiries("inquiries")
        request.assert_not_awaited()
        assert actions.visible_inquiry_rows() is None

    asyncio.run(exercise())


def test_inquiry_view_selection_and_return_preserve_focus(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """本人の現在ページにある受付を開き、別ページや別役割へ移動したときはフォーカスを奪わない。"""
    actions = portal_module("actions.inquiries")
    location = SimpleNamespace(hash="#/inquiries?scope=mine&offset=20")
    monkeypatch.setattr(actions.window, "location", location, raising=False)
    own_key, other_key, off_page = "1" * 32, "2" * 32, "3" * 32
    rows = [{"inquiry_id": other_key, "own": False}, {"inquiry_id": own_key, "own": True}]
    rows += [{"inquiry_id": f"{n:032x}", "own": True} for n in range(18)]
    rows += [{"inquiry_id": off_page, "own": True}]
    actions.ctx.update(
        me={"subject": "synthetic-member", "admin": False}, inquiry_offset=20, inquiry_incoming=False
    )
    actions.ctx.update(inquiries=rows, inquiry_view=actions.inquiry_view_key())

    async def navigate(path: str) -> None:
        location.hash = "#/" + path
        actions.ctx["inquiry_view"] = actions.inquiry_view_key()

    go = AsyncMock(side_effect=navigate)
    monkeypatch.setattr(actions, "go", go)
    assert actions.own_inquiries_path(20, "不正な指定") == "inquiries?scope=mine&offset=20"
    for offset, key in ((0, own_key), (20, other_key), (20, off_page), (20, "invalid")):
        asyncio.run(actions.show_own_inquiry(offset, key))
    asyncio.run(actions.return_to_own_inquiries(20, own_key))
    go.assert_not_awaited()
    asyncio.run(actions.show_own_inquiry(20, own_key))
    go.assert_awaited_once_with(f"inquiries?scope=mine&offset=20&selected={own_key}")
    assert actions.ctx.pop("navigation_focus") == "own-inquiry-detail"
    asyncio.run(actions.return_to_own_inquiries(20, own_key))
    go.assert_awaited_with("inquiries?scope=mine&offset=20")
    assert actions.ctx.pop("navigation_focus") == "own-inquiry-row:" + own_key
    actions.ctx["inquiry_incoming"] = True
    assert actions.own_inquiry_row(own_key) is None
    actions.ctx["inquiry_incoming"] = False
    go.side_effect = lambda _path: setattr(location, "hash", "#/home")
    asyncio.run(actions.show_own_inquiry(20, own_key))
    assert "navigation_focus" not in actions.ctx


@pytest.mark.parametrize(
    ("returned_key", "answer", "is_current", "acknowledge"),
    [
        pytest.param(
            "chosen",
            "確定回答",
            True,
            True,
            id="same-receipt-answered",
            marks=pytest.mark.case_detail("同じ受付の確定回答を表示する"),
        ),
        pytest.param(
            "another",
            "別の回答",
            True,
            False,
            id="different-receipt",
            marks=pytest.mark.case_detail("別の受付を既回答とみなさない"),
        ),
        pytest.param(
            "chosen",
            None,
            True,
            False,
            id="not-answered",
            marks=pytest.mark.case_detail("同じ受付が未回答なら競合を伝える"),
        ),
        pytest.param(
            "chosen",
            "確定回答",
            False,
            False,
            id="inactive-list",
            marks=pytest.mark.case_detail("前の表示対象の結果では確定を伝えない"),
        ),
    ],
)
def test_inquiry_reply_conflict_only_acknowledges_current_receipt(
    portal_module: Callable[[str], ModuleType],
    monkeypatch: pytest.MonkeyPatch,
    returned_key: str,
    answer: str | None,
    is_current: bool,
    acknowledge: bool,
) -> None:
    """回答の競合後、同じ受付の最新回答だけを確定済みと伝え、回答を再送しない。"""
    actions = portal_module("actions.inquiries")
    location = SimpleNamespace(hash="#/inquiries?scope=incoming")
    monkeypatch.setattr(actions.window, "location", location, raising=False)
    actions.ctx.update(me={"subject": "synthetic-admin", "admin": True}, inquiry_incoming=True)
    error = actions.client.ResponseError("確定内容が競合しました", status=409)
    submit = AsyncMock(side_effect=error)
    monkeypatch.setattr(actions.messages_api, "reply", submit)
    monkeypatch.setattr(actions, "value", lambda _name: "運営の合成回答")

    async def reload() -> None:
        actions.ctx.update(
            inquiries=[{"inquiry_id": returned_key, "answer": answer}],
            inquiry_view=actions.inquiry_view_key() if is_current else None,
        )

    refresh = AsyncMock(side_effect=reload)
    monkeypatch.setattr(actions, "load", refresh)
    if acknowledge:
        asyncio.run(actions.reply_inquiry("chosen"))
        assert actions.ctx["message"] == "すでに回答済みです。先に確定した回答を表示しました。"
    else:
        with pytest.raises(actions.client.ResponseError) as original:
            asyncio.run(actions.reply_inquiry("chosen"))
        assert original.value is error
        assert actions.ctx.get("message") != "すでに回答済みです。先に確定した回答を表示しました。"
    submit.assert_awaited_once_with("chosen", {"answer": "運営の合成回答"})
    refresh.assert_awaited_once()
