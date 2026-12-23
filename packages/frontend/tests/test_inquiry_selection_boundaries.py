"""本人と運営の問い合わせ選択・戻る操作・最新の表示に関する境界を確かめる。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from test_components import render
from test_required_people_support import content

KEY = "1" * 32
OTHER = "2" * 32


def test_incoming_selection_keeps_page_and_refuses_other_scope(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """運営宛て受付の現ページだけを選び、戻る操作と権限喪失を区別する。"""
    actions = portal_module("actions.inquiries")
    location = SimpleNamespace(hash="#/inquiries?scope=incoming&offset=20")
    monkeypatch.setattr(actions.window, "location", location, raising=False)
    ctx = actions.ctx
    rows = [{"inquiry_id": KEY, "own": False}, {"inquiry_id": OTHER, "own": False}]
    ctx.update(me={"subject": "admin", "admin": True}, inquiry_incoming=True, inquiry_offset=20)

    def sync_view() -> None:
        ctx.update(inquiry_view=actions.inquiry_view_key(), inquiries=rows)

    async def go(path: str) -> None:
        location.hash = "#/" + path
        sync_view()

    navigation = AsyncMock(side_effect=go)
    monkeypatch.setattr(actions, "go", navigation)
    sync_view()
    assert actions.incoming_inquiry_row(KEY) is rows[0]
    assert actions.incoming_inquiry_row("invalid") is None
    assert actions.incoming_inquiry_row("3" * 32) is None
    assert actions.own_inquiry_row(KEY) is None
    asyncio.run(actions.select_incoming_inquiry(0, KEY))
    asyncio.run(actions.select_incoming_inquiry(20, "3" * 32))
    navigation.assert_not_awaited()
    asyncio.run(actions.select_incoming_inquiry(20, KEY))
    assert ctx["navigation_focus"] == "incoming-inquiry-detail"
    asyncio.run(actions.return_to_incoming_inquiries(20, OTHER))
    assert navigation.await_count == 1
    asyncio.run(actions.return_to_incoming_inquiries(20, KEY))
    assert ctx["navigation_focus"] == "incoming-inquiry-row:" + KEY
    assert location.hash == "#/inquiries?scope=incoming&offset=20"
    ctx["me"] = {"subject": "admin", "admin": False}
    assert actions.incoming_inquiry_row(KEY) is None
    asyncio.run(actions.select_incoming_inquiry(20, KEY))
    assert navigation.await_count == 2


def test_incoming_navigation_does_not_restore_stale_focus(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """選択中に他画面へ移動した場合は遅延応答でフォーカスを変更しない。"""
    actions = portal_module("actions.inquiries")
    location = SimpleNamespace(hash="#/inquiries?scope=incoming&offset=20")
    monkeypatch.setattr(actions.window, "location", location, raising=False)
    ctx = actions.ctx
    ctx.update(me={"subject": "admin", "admin": True}, inquiry_incoming=True, inquiry_offset=20)
    ctx.update(inquiry_view=actions.inquiry_view_key(), inquiries=[{"inquiry_id": KEY}])
    ctx.pop("navigation_focus", None)

    async def go_elsewhere(_path: str) -> None:
        location.hash = "#/home"

    monkeypatch.setattr(actions, "go", go_elsewhere)
    asyncio.run(actions.select_incoming_inquiry(20, KEY))
    assert "navigation_focus" not in ctx
    location.hash = "#/inquiries?scope=incoming&offset=20&selected=" + KEY
    ctx["inquiry_view"] = actions.inquiry_view_key()
    asyncio.run(actions.return_to_incoming_inquiries(20, KEY))
    assert "navigation_focus" not in ctx


def test_inquiry_page_scope_and_paging(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """本人と運営のページ移動で、選択を解除し別の範囲の操作を送らない。"""
    actions = portal_module("actions.inquiries")
    location = SimpleNamespace(hash="#/inquiries?scope=incoming&offset=20&selected=" + KEY)
    monkeypatch.setattr(actions.window, "location", location, raising=False)
    ctx = actions.ctx
    ctx.update(me={"subject": "admin", "admin": True}, inquiry_incoming=True, inquiry_offset=20)
    ctx.update(inquiry_view=actions.inquiry_view_key(), inquiries=[{"inquiry_id": KEY}])
    go, load = AsyncMock(), AsyncMock()
    monkeypatch.setattr(actions, "go", go)
    monkeypatch.setattr(actions, "load", load)
    asyncio.run(actions.inquiry_page(False, 40))
    go.assert_not_awaited()
    asyncio.run(actions.inquiry_page(True, 40))
    go.assert_awaited_once_with("inquiries?scope=incoming&offset=40")
    assert ctx["inquiry_offset"] == 40
    location.hash = "#/inquiries?scope=incoming&offset=40"
    ctx["inquiry_view"] = actions.inquiry_view_key()
    asyncio.run(actions.inquiry_page(True, 60))
    load.assert_awaited_once()
    assert ctx["inquiry_offset"] == 60


def test_inquiry_reply_error_distinguishes_conflict_and_retry(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """短い回答や通信エラーを成功扱いせず、他人の確定回答を上書きしない。"""
    actions = portal_module("actions.inquiries")
    monkeypatch.setattr(actions, "value", lambda _name: "短")
    reply, load = AsyncMock(), AsyncMock()
    monkeypatch.setattr(actions.messages_api, "reply", reply)
    monkeypatch.setattr(actions, "load", load)
    with pytest.raises(actions.client.InputError, match="回答を入力"):
        asyncio.run(actions.reply_inquiry(KEY))
    reply.assert_not_awaited()
    monkeypatch.setattr(actions, "value", lambda _name: "合成の回答")
    reply.side_effect = actions.client.ResponseError("障害", status=503)
    with pytest.raises(actions.client.ResponseError, match="障害"):
        asyncio.run(actions.reply_inquiry(KEY))
    load.assert_not_awaited()
    reply.side_effect = actions.client.ResponseError("同時回答", status=409)
    load.side_effect = actions.client.ResponseError("再取得失敗", status=503)
    with pytest.raises(actions.client.ResponseError, match="同時回答"):
        asyncio.run(actions.reply_inquiry(KEY))
    load.side_effect = None
    monkeypatch.setattr(
        actions, "visible_inquiry_rows", lambda: [{"inquiry_id": OTHER, "answer": "他の回答"}]
    )
    with pytest.raises(actions.client.ResponseError, match="同時回答"):
        asyncio.run(actions.reply_inquiry(KEY))


def test_inquiry_detail_preserves_title_sender_and_answer_state(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """受付詳細では歴史的な未登録値を推定せず、同じ回答状態に沿って操作を表示する。"""
    screen = portal_module("components.inquiries")
    record = {"inquiry_id": KEY, "question": "合成の質問", "answer": None, "own": True}
    own = content(render(screen.own_detail, record, 20)[1])
    assert "件名未設定" in own and "回答待ち" in own
    assert "送信者" not in own and "回答を送信" not in own
    unassigned = content(render(screen.incoming_detail, record, 20)[1])
    assert "氏名未登録" in unassigned and "未回答" in unassigned and "回答を送信" in unassigned
    record.update(title="合成件名", sender_name="合成送信者", answer="合成回答")
    for state in (True, False):
        record["awaiting_confirmation"] = state
        incoming = content(render(screen.incoming_detail, record, 20)[1])
        own = content(render(screen.own_detail, record, 20)[1])
        label = "利用者確認待ち" if state else "完了"
        assert label in incoming and label in own and "合成回答" in own and "合成回答" in incoming
        assert "合成送信者" in incoming and "合成送信者" not in own
        assert "回答を送信" not in incoming


def test_inquiry_list_keeps_admin_and_owner_selection_separate(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同じ番号を持つ一覧内選択は本人/運営の画面で別々に扱い、空の一覧も明示する。"""
    screen = portal_module("components.inquiries")
    actions = portal_module("actions.inquiries")
    location = SimpleNamespace(hash="#/inquiries?scope=incoming&offset=20&selected=" + KEY)
    monkeypatch.setattr(actions.window, "location", location, raising=False)
    ctx = actions.ctx
    first = dict(
        inquiry_id=KEY, title="件名A", question="本文A", answer=None, own=True, sender_name="合成名"
    )
    second = dict(inquiry_id=OTHER, title=None, question="本文B", answer="回答B", own=False)
    ctx.update(me={"subject": "admin", "admin": True}, inquiry_incoming=True, inquiry_offset=20)
    ctx.update(inquiry_view=actions.inquiry_view_key(), inquiries=[first, second])
    admin_dom = render(screen.inquiries)[1]
    admin_text = content(admin_dom)
    assert "運営あての問い合わせの詳細" in admin_text and "合成名" in admin_text
    assert "氏名未登録" in admin_text and "完了" in admin_text
    selected = [
        b for b in admin_dom.getElementsByTagName("button") if b.getAttribute("aria-current") == "true"
    ]
    assert len(selected) == 1 and selected[0].getAttribute("id") == "incoming-inquiry-select-" + KEY
    location.hash = "#/inquiries?scope=mine&offset=20&selected=" + KEY
    ctx.update(me={"subject": "consumer", "admin": False}, inquiry_incoming=False)
    ctx.update(inquiry_view=actions.inquiry_view_key())
    dom = render(screen.inquiries)[1]
    assert "問い合わせの詳細" in content(dom) and "合成名" not in content(dom)
    assert "own-inquiry-select-" + KEY in dom.toxml()
    assert "own-inquiry-select-" + OTHER not in dom.toxml()
    ctx["inquiries"] = []
    assert "問い合わせはありません。" in content(render(screen.inquiries)[1])


def test_task_board_provider_scope_and_late_response(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """提供元の担当受付は本人が対応できる表示だけに出し、他の役割・遅れて届いた応答を拒む。"""
    tasks = portal_module("actions.task_board")
    screen = portal_module("components.task_board")
    ctx = tasks.ctx
    me = {"subject": "provider", "admin": False, "owners": ["supply"]}
    ctx.update(me=me, board={"scope": "actionable"})
    monkeypatch.setattr(tasks.access, "request_list", AsyncMock(return_value=[]))
    monkeypatch.setattr(tasks.products, "publication_requests", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        tasks.messages, "inquiry_board", AsyncMock(return_value={"unanswered": [], "answered": []})
    )
    monkeypatch.setattr(tasks.messages, "task_reviews", AsyncMock(return_value=[]))
    assigned = dict(inquiry_id=KEY, asset_name="配送API", title="担当依頼", status="回答待ち")
    completed = dict(inquiry_id=OTHER, asset_name="別のAPI", title="完了の依頼", status="完了")
    fetch = AsyncMock(return_value=[assigned, completed])
    monkeypatch.setattr(tasks.client, "request_rows", fetch)
    asyncio.run(tasks.fetch_board({}))
    fetch.assert_awaited_once_with("/provider-inquiries?scope=assigned")
    result = content(render(screen.task_board)[1])
    assert "担当依頼" in result and "配送API" in result and "完了の依頼" not in result
    ctx["board"]["scope"] = "mine"
    asyncio.run(tasks.fetch_board({}))
    assert fetch.await_count == 1 and "担当依頼" not in content(render(screen.task_board)[1])
    ctx["board"]["scope"] = "actionable"
    ctx["me"] = {**me, "owners": []}
    asyncio.run(tasks.fetch_board({}))
    assert fetch.await_count == 1 and ctx["board"]["provider_inquiries"] == []
    ctx["me"] = me
    fetch.side_effect = tasks.client.ResponseError("旧サーバーに経路なし", status=404)
    asyncio.run(tasks.fetch_board({}))
    assert ctx["board"]["provider_inquiries"] == []
    fetch.side_effect = tasks.client.ResponseError("依存障害", status=503)
    with pytest.raises(tasks.client.ResponseError, match="依存障害"):
        asyncio.run(tasks.fetch_board({}))
    before = ctx["board"]

    async def old_response(_path: str) -> list[dict[str, str]]:
        ctx["me"] = {**me, "subject": "other"}
        return [assigned]

    fetch.side_effect = old_response
    asyncio.run(tasks.fetch_board({}))
    assert ctx["board"] is before and not ctx["board"]["provider_inquiries"]
