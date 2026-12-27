"""提供元への問い合わせで、役割・画面・通信の境界を単体で確かめる。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from test_components import elements, render
from test_required_people_support import content

KEY = "1" * 32
OTHER = "2" * 32
ROUTE = "#/provider-inquiries"
ACCOUNT = (ROUTE, "requester", ("supply",), False)


def test_admin_assignment_candidates_only_for_the_visible_receipt(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """管理者が現在の20件から選んだ受付だけの担当候補を取得し、本文は取得しない。"""
    actions = portal_module("actions.provider_inquiries")
    location = SimpleNamespace(hash=ROUTE)
    monkeypatch.setattr(actions, "window", SimpleNamespace(location=location))
    assert actions.view_identity() == (ROUTE, "", (), False)
    actions.ctx["me"] = {"subject": "admin", "owners": ["supply", "finance"], "admin": True}
    assert actions.view_identity() == (ROUTE, "admin", ("finance", "supply"), True)
    row = {"inquiry_id": KEY}
    sentinel = {"inquiry_id": OTHER}
    candidates = [{"subject": "on-duty", "label": "担当の合成名"}]
    rows = [row] + [{"inquiry_id": f"{n:032x}"} for n in range(19)] + [sentinel]
    request_rows = AsyncMock(side_effect=[rows, candidates, rows, rows])
    request_detail = AsyncMock()
    monkeypatch.setattr(actions.client, "request_rows", request_rows)
    monkeypatch.setattr(actions.client, "request_object", request_detail)
    params = {"scope": "triage", "offset": "20", "selected": KEY}
    monkeypatch.setattr(actions, "route_params", lambda: params)
    asyncio.run(actions.load_provider_inquiries("provider-inquiries"))
    assert actions.current_snapshot()["candidates"] == candidates
    assert [call.args for call in request_rows.await_args_list] == [
        ("/provider-inquiries?scope=triage&offset=20",),
        (f"/provider-inquiries/{KEY}/assignment",),
    ]
    request_detail.assert_not_awaited()
    location.hash = "#/tasks"
    assert actions.current_snapshot() is None
    location.hash = ROUTE
    params["selected"] = OTHER
    asyncio.run(actions.load_provider_inquiries("provider-inquiries"))
    assert actions.current_snapshot()["selected"] is None
    assert request_rows.await_count == 3
    params.update(scope="other-scope", selected="../outside", offset="12345678")
    asyncio.run(actions.load_provider_inquiries("provider-inquiries"))
    request_rows.assert_awaited_with("/provider-inquiries?scope=mine&offset=0")
    request_detail.assert_not_awaited()


def test_out_of_order_reads_do_not_replace_newer_assignment_state(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """同じURLと同じ利用者でも古い応答が後着したら、新しい担当一覧を置き換えない。"""
    actions = portal_module("actions.provider_inquiries")
    monkeypatch.setattr(actions, "view_identity", lambda: ACCOUNT)
    monkeypatch.setattr(actions, "route_params", lambda: {"scope": "assigned"})
    first = [{"inquiry_id": KEY}]
    fresh = [{"inquiry_id": OTHER}]

    async def timeline() -> None:
        started, release = asyncio.Event(), asyncio.Event()

        async def older(_url: str) -> list[dict[str, str]]:
            started.set()
            await release.wait()
            return first

        request_rows = AsyncMock(side_effect=older)
        monkeypatch.setattr(actions.client, "request_rows", request_rows)
        old = asyncio.create_task(actions.load_provider_inquiries("provider-inquiries"))
        try:
            await asyncio.wait_for(started.wait(), timeout=2)
            request_rows.side_effect = None
            request_rows.return_value = fresh
            await actions.load_provider_inquiries("provider-inquiries")
        finally:
            release.set()
            await old
        assert actions.current_snapshot()["rows"] == fresh and request_rows.await_count == 2

    asyncio.run(timeline())


def test_create_form_accepts_only_current_matching_public_product(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """商品ID不正・別商品・非公開・別利用者への切替は共有フォームを表示しない。"""
    actions = portal_module("actions.provider_inquiries")
    view = portal_module("components.provider_inquiries")
    identity = Mock(return_value=ACCOUNT)
    monkeypatch.setattr(actions, "view_identity", identity)
    record: dict[str, str | bool] = {"id": KEY, "name": "合成API", "owner": "supply", "published": True}
    fetch = AsyncMock(return_value=record)
    monkeypatch.setattr(actions.products, "asset", fetch)
    prefix = "provider-inquiries/create/"
    actions.ctx["provider_inquiry_form"] = {"asset": record, "identity": ("#/old", "", (), False)}
    assert "提供元を確認できませんでした" in content(render(view.provider_inquiry_create)[1])
    asyncio.run(actions.load_provider_inquiry_form(prefix + "../private"))
    fetch.assert_not_awaited()
    assert actions.ctx["provider_inquiry_form"] is None
    for unavailable in ({**record, "id": OTHER}, {**record, "published": False}):
        fetch.return_value = unavailable
        asyncio.run(actions.load_provider_inquiry_form(prefix + KEY))
        assert actions.ctx["provider_inquiry_form"] is None

    async def signed_out(_key: str) -> dict[str, str | bool]:
        identity.return_value = ("#/login", "", (), False)
        return record

    fetch.side_effect = signed_out
    asyncio.run(actions.load_provider_inquiry_form(prefix + KEY))
    assert actions.ctx["provider_inquiry_form"] is None
    identity.return_value = ACCOUNT
    fetch.side_effect = None
    fetch.return_value = record
    asyncio.run(actions.load_provider_inquiry_form(prefix + KEY + "?ignored=true"))
    fetch.assert_awaited_with(KEY)
    loaded = actions.ctx.get("provider_inquiry_form")
    assert isinstance(loaded, dict) and loaded["asset"] == record


def test_form_input_events_keep_the_draft_and_record_explicit_unchecking(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """入力後に再描画しても件名・本文を保持し、取り消した共有同意は復活しない。"""
    actions = portal_module("actions.provider_inquiries")
    view = portal_module("components.provider_inquiries")
    monkeypatch.setattr(actions, "view_identity", lambda: ACCOUNT)
    form: dict[str, object] = {
        "identity": ACCOUNT,
        "asset": {"id": KEY, "name": "合成API", "owner": "supply"},
    }
    actions.ctx["provider_inquiry_form"] = form
    page, _ = render(view.provider_inquiry_create)
    listeners = {
        (tag.attrs.get("id"), event): callback
        for tag in page.refs.values()
        for _, event, callback in tag._added_event_listeners
    }
    for field, new in (("title", "再描画する件名"), ("question", "再描画する問い合わせ本文")):
        listeners[f"provider-inquiry-{field}", "input"](
            SimpleNamespace(target=SimpleNamespace(value=new))
        )
    toggle = listeners["provider-inquiry-consent", "change"]
    toggle(SimpleNamespace(target=SimpleNamespace(checked=True)))
    assert form["consent"] is True
    toggle(SimpleNamespace(target=SimpleNamespace(checked=False)))
    _, dom = render(view.provider_inquiry_create)
    by_id = elements(dom)
    assert by_id["provider-inquiry-title"].getAttribute("value") == "再描画する件名"
    assert "再描画する問い合わせ本文" in content(by_id["provider-inquiry-question"])
    assert form["consent"] is False


def test_send_rejects_stale_form_and_field_limits_then_ignores_completion_after_navigation(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """無効入力は未送信とし、後着した成功応答で他の画面へ戻らない。"""
    actions = portal_module("actions.provider_inquiries")
    identity = Mock(return_value=ACCOUNT)
    monkeypatch.setattr(actions, "view_identity", identity)
    new_key = Mock(return_value=OTHER)
    monkeypatch.setattr(actions, "window", SimpleNamespace(crypto=SimpleNamespace(randomUUID=new_key)))
    checkbox = SimpleNamespace(checked=True)
    element = Mock(return_value=None)
    monkeypatch.setattr(actions, "document", SimpleNamespace(getElementById=element))
    inputs: dict[str, str] = {}
    monkeypatch.setattr(actions, "value", inputs.__getitem__)
    post, go = AsyncMock(), AsyncMock()
    monkeypatch.setattr(actions.client, "request_object", post)
    monkeypatch.setattr(actions, "go", go)
    for variant in (None, {"identity": ("#/old", "a", (), False)}, {"identity": ACCOUNT}):
        actions.ctx["provider_inquiry_form"] = variant
        with pytest.raises(actions.client.InputError, match="共有を確認"):
            asyncio.run(actions.send_provider_inquiry())
    element.return_value = checkbox
    form = {"identity": ACCOUNT, "asset": {"id": KEY}}
    actions.ctx["provider_inquiry_form"] = form
    for title, text in (("", "本文"), ("仮" * 121, "本文"), ("件名", "一"), ("件名", "仮" * 2001)):
        inputs.update({"provider-inquiry-title": title, "provider-inquiry-question": text})
        with pytest.raises(actions.client.InputError, match="120文字"):
            asyncio.run(actions.send_provider_inquiry())
    post.assert_not_awaited()
    inputs.update({"provider-inquiry-title": "仮" * 120, "provider-inquiry-question": "仮" * 2000})
    post.return_value = {"inquiry_id": None}
    with pytest.raises(actions.client.ResponseError, match="同じ受付番号"):
        asyncio.run(actions.send_provider_inquiry())
    go.assert_not_awaited()
    assert form["inquiry_id"] == OTHER

    async def completed_elsewhere(*_args: object) -> dict[str, str]:
        identity.return_value = ("#/tasks", "requester", ("supply",), False)
        return {"inquiry_id": KEY}

    new_key.return_value = KEY
    inputs["provider-inquiry-title"] = "変更後の件名"
    post.side_effect = completed_elsewhere
    asyncio.run(actions.send_provider_inquiry())
    post.assert_awaited_with(
        "/provider-inquiries",
        "POST",
        {
            "inquiry_id": KEY,
            "asset_id": KEY,
            "title": inputs["provider-inquiry-title"],
            "question": inputs["provider-inquiry-question"],
            "share_with_provider": True,
        },
    )
    assert new_key.call_count == 2
    go.assert_not_awaited()


def test_assignment_selection_and_reply_respect_selected_receipt_and_navigation(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """現在の受付の明示候補のみ保存し、短い返信や選択なしを拒み、画面離脱後に再読込しない。"""
    actions = portal_module("actions.provider_inquiries")
    current = Mock()
    field = Mock(return_value="provider-a")
    sent, reload = AsyncMock(), AsyncMock()
    monkeypatch.setattr(actions, "current_snapshot", current)
    monkeypatch.setattr(actions, "value", field)
    monkeypatch.setattr(actions.client, "api", sent)
    monkeypatch.setattr(actions, "load", reload)
    selected: dict[str, str | int] = {"inquiry_id": KEY, "revision": 3}
    snapshot: dict[str, object] = {
        "scope": "triage",
        "selected": selected,
        "candidates": [{"subject": "provider-a"}],
    }
    for stale in (None, {"selected": None}, {**snapshot, "selected": {**selected, "inquiry_id": OTHER}}):
        current.return_value = stale
        with pytest.raises(actions.client.InputError, match="対象が更新"):
            asyncio.run(actions.update_inquiry("assignment", KEY, 3))
    sent.assert_not_awaited()
    current.return_value = snapshot
    asyncio.run(actions.update_inquiry("assignment", KEY, 3))
    sent.assert_awaited_once_with(
        f"/provider-inquiries/{KEY}/assignment", "PUT", {"assignee": "provider-a", "revision": 3}
    )
    reload.assert_awaited_once()
    snapshot.update(scope="assigned", record={"title": "合成件名"})
    field.return_value = "一"
    with pytest.raises(actions.client.InputError, match="回答を入力"):
        asyncio.run(actions.update_inquiry("reply", KEY, 3))
    assert sent.await_count == 1
    field.return_value = "合成の回答"

    async def leaving(*_args: object) -> None:
        current.return_value = None

    sent.side_effect = leaving
    asyncio.run(actions.update_inquiry("reply", KEY, 3))
    sent.assert_awaited_with(
        f"/provider-inquiries/{KEY}/reply", "PUT", {"answer": "合成の回答", "revision": 3}
    )
    reload.assert_awaited_once()


def test_inquiry_navigation_preserves_scope_and_offers_only_appropriate_entries(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """本人・提供元・運営の入口を分け、ページ移動と受付リンクに役割と位置を維持する。"""
    actions = portal_module("actions.provider_inquiries")
    view = portal_module("components.provider_inquiries")
    snapshot = Mock(return_value=None)
    monkeypatch.setattr(actions, "current_snapshot", snapshot)

    def links() -> dict[str, str]:
        _, dom = render(view.provider_inquiries)
        return {
            el.getAttribute("aria-label") or content(el): el.getAttribute("href")
            for el in dom.getElementsByTagName("a")
        }

    assert not links()
    actions.ctx["me"] = {"subject": "provider", "owners": ["supply"]}
    assert set(links()) == {"自分の問い合わせ", "自分の担当のみ"}
    actions.ctx["me"]["admin"] = True
    assert set(links()) == {"自分の問い合わせ", "自分の担当のみ", "担当を設定"}
    snapshot.return_value = {"scope": "assigned", "offset": 20, "selected": None, "rows": []}
    assert "問い合わせはありません" in content(render(view.provider_inquiries)[1])
    assert links()["前へ"].endswith("scope=assigned&offset=0")
    rows = [
        {
            "title": "受付 " + str(i) if i else None,
            "asset_name": "対象API",
            "status": "回答待ち",
            "inquiry_id": f"{i:032x}",
        }
        for i in range(21)
    ]
    first_receipt_id = rows[0]["inquiry_id"]
    assert isinstance(first_receipt_id, str)
    snapshot.return_value.update(rows=rows, selected=rows[0], record=None)
    result = links()
    assert result["対象API"].endswith("scope=assigned&offset=20&selected=" + first_receipt_id)
    assert result["次へ"].endswith("scope=assigned&offset=40")
    assert "受付 20" not in result
    assert "閲覧できる担当ではなくなりました" in content(render(view.provider_inquiries)[1])
    snapshot.return_value.update(offset=0, rows=rows[:1], selected=None)
    first_page = links()
    assert "前へ" not in first_page and "次へ" not in first_page
    assert first_page["対象API"].endswith("scope=assigned&offset=0&selected=" + first_receipt_id)


def test_detail_exposes_only_current_role_permitted_controls(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """運営は本文を読まずに担当を選び、回答の確認は受付本人・確認待ちのときだけ出す。"""
    view = portal_module("components.provider_inquiries")
    selected = {"inquiry_id": KEY, "revision": 3, "status": "利用者確認待ち", "asset_name": "合成API"}
    record = {
        "title": "合成件名",
        "question": "合成の本文",
        "answer": "合成の回答",
        "own": False,
        "status": "利用者確認待ち",
    }
    snapshot = {
        "scope": "triage",
        "selected": selected,
        "candidates": [{"subject": "on-duty", "label": "合成の担当者"}],
        "record": record,
    }

    def panel() -> str:
        return content(render(view.provider_inquiry_panel, snapshot)[1])

    triage = panel()
    assert "合成の担当者" in triage and "割当解除" in triage and "担当を保存" in triage
    assert "合成の本文" not in triage and "合成の回答" not in triage
    snapshot["scope"] = "assigned"
    answered = panel()
    assert "合成の本文" in answered and "合成の回答" in answered
    assert "回答を確認して完了" not in answered and "回答を送信" not in answered
    snapshot["scope"] = "mine"
    record["own"] = True
    assert "回答を確認して完了" in panel()
    record["status"] = "完了"
    assert "回答を確認して完了" not in panel()
    record["answer"] = None
    assert "回答を送信" not in panel()
    snapshot["scope"] = "assigned"
    assert "回答を送信" in panel()


def test_task_board_only_renders_pending_provider_work_and_drops_old_account_responses(
    portal_module: Callable[[str], ModuleType], monkeypatch: pytest.MonkeyPatch
) -> None:
    """現在の提供者の担当一覧だけを取得し、回答済みや旧アカウントのカードを表示しない。"""
    actions = portal_module("actions.task_board")
    view = portal_module("components.task_board")
    me = {"subject": "provider", "owners": ["supply"], "projects": ["supply"], "admin": False}
    actions.ctx["me"] = me
    monkeypatch.setattr(actions, "board_location", lambda: "#/tasks")
    monkeypatch.setattr(actions.access, "request_list", AsyncMock(return_value=[]))
    monkeypatch.setattr(actions.products, "publication_requests", AsyncMock(return_value=[]))
    monkeypatch.setattr(
        actions.messages,
        "inquiry_board",
        AsyncMock(
            return_value={
                "unanswered": [],
                "answered": [],
                "awaiting": [],
                "completed": [],
            }
        ),
    )
    monkeypatch.setattr(actions.messages, "task_reviews", AsyncMock(return_value=[]))
    pending = {"inquiry_id": KEY, "title": "未回答の担当受付", "asset_name": "API", "status": "回答待ち"}
    answered = {
        "inquiry_id": OTHER,
        "title": "回答済み受付",
        "asset_name": "API",
        "status": "利用者確認待ち",
    }
    provider = AsyncMock(return_value=[pending, answered])
    monkeypatch.setattr(actions.client, "request_rows", provider)
    actions.ctx["board"] = {"scope": "all"}
    asyncio.run(actions.fetch_board({}))
    provider.assert_not_awaited()
    actions.ctx["board"]["scope"] = "actionable"
    asyncio.run(actions.fetch_board({}))
    provider.assert_awaited_once_with("/provider-inquiries?scope=assigned")
    text = content(render(view.task_board)[1])
    assert "未回答の担当受付" in text and "回答済み受付" not in text
    actions.ctx["board"]["scope"] = "all"
    assert "未回答の担当受付" not in content(render(view.task_board)[1])
    actions.ctx["board"]["scope"] = "actionable"
    provider.side_effect = actions.client.ResponseError("旧版では未対応", status=404)
    asyncio.run(actions.fetch_board({}))
    assert actions.ctx["board"]["provider_inquiries"] == []
    provider.side_effect = actions.client.ResponseError("名簿障害", status=503)
    with pytest.raises(actions.client.ResponseError, match="名簿障害"):
        asyncio.run(actions.fetch_board({}))

    async def switched(_url: str) -> list[dict[str, str]]:
        actions.ctx["me"] = {
            "subject": "other",
            "owners": ["finance"],
            "projects": ["finance"],
            "admin": False,
        }
        return [pending]

    provider.side_effect = switched
    asyncio.run(actions.fetch_board({}))
    assert actions.ctx["board"]["provider_inquiries"] == []
