"""入力エラーの修正、離脱の確認、共有URLとAPI Docsの入力例を検証する。"""

import asyncio
from collections.abc import Callable
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

Module = Callable[[str], ModuleType]


def test_validation_response_preserves_fields(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """複数の検証エラーを元の欄と制約値に対応させ、認証情報は保持する。"""
    api = portal_module("apis.client")
    store = Mock()
    reply = Mock(ok=False, status=422, headers={"x-request-id": "trace"})
    issues = [
        "不正な項目",
        {"loc": ["body", "slug"], "type": "string_pattern_mismatch"},
        {"loc": ["body", "offers", "terms"], "type": "string_too_short", "ctx": {"min_length": 3}},
        {"loc": ["query", "q"], "type": "string_too_long", "ctx": {"max_length": 20}},
        {"loc": ["body", "reason"], "type": "missing"},
        {"loc": [], "msg": "入力全体を確認してください"},
    ]
    reply.json = AsyncMock(return_value={"detail": issues})
    fetch = AsyncMock(return_value=reply)
    monkeypatch.setattr(api, "screen_headers", lambda: {})
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setattr(api, "pyfetch", fetch)
    with pytest.raises(api.FieldError) as error:
        asyncio.run(api.api("/listings", "POST", {"slug": "1"}))
    assert "先頭を半角英小文字" in error.value.fields["slug"]
    assert error.value.fields["offers.terms"] == "offers.terms：3文字以上で入力してください。"
    assert error.value.fields["q"] == "q：20文字以内で入力してください。"
    assert error.value.fields["reason"] == "reason：入力してください。"
    assert error.value.fields[""] == "入力全体を確認してください"
    store.removeItem.assert_not_called()


def test_invitation_email_feedback_is_scoped(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """招待メールの422の形式不備だけを言い換え、別の制約や操作には影響させない。"""
    api = portal_module("apis.client")
    store = Mock()
    reply = Mock(ok=False, headers={"x-request-id": "trace"})
    monkeypatch.setattr(api, "screen_headers", lambda: {})
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setattr(api, "pyfetch", AsyncMock(return_value=reply))
    correction = "メールアドレスを name@example.test のような形式で入力してください。"
    for path, method, status, kind, expected in (
        ("/members", "POST", 422, "string_pattern_mismatch", correction),
        ("/another", "POST", 422, "string_pattern_mismatch", "email：元の理由"),
        ("/members", "PATCH", 422, "string_pattern_mismatch", "email：元の理由"),
        ("/members", "POST", 400, "string_pattern_mismatch", "email：元の理由"),
        ("/members", "POST", 422, "string_too_long", "email：150文字以内で入力してください。"),
    ):
        reply.status = status
        reply.json = AsyncMock(
            return_value={
                "detail": [
                    {
                        "loc": ["body", "email"],
                        "type": kind,
                        "msg": "元の理由",
                        "ctx": {"max_length": 150},
                    }
                ]
            }
        )
        with pytest.raises(api.FieldError) as error:
            asyncio.run(api.api(path, method, {"email": "invite-format-new"}))
        assert error.value.fields == {"email": expected}
    store.removeItem.assert_not_called()


def test_session_and_general_errors(portal_module: Module, monkeypatch: pytest.MonkeyPatch) -> None:
    """再認証、権限不足、業務上の拒否、応答形式の異常を区別する。"""
    api = portal_module("apis.client")
    store = Mock()
    store.getItem.return_value = "current"
    monkeypatch.setattr(api, "store", store)
    monkeypatch.setattr(api, "screen_headers", lambda: {})
    monkeypatch.setattr(api, "report", Mock())
    for code, payload, explanation in (
        (401, {}, "再度ログイン"),
        (403, [], "権限がありません"),
        (409, {"detail": "掲載は終了しました"}, "掲載は終了しました"),
        (422, {"detail": []}, "再度お試し"),
    ):
        reply = Mock(ok=False, status=code, headers={})
        reply.json = AsyncMock(return_value=payload)
        monkeypatch.setattr(api, "pyfetch", AsyncMock(return_value=reply))
        with pytest.raises(api.ResponseError, match=explanation) as error:
            asyncio.run(api.api("/listings"))
        assert str(code) not in str(error.value)
    store.removeItem.assert_called_once_with("access")
    for ok, explanation in ((False, "再度お試し"), (True, "応答を読み取れません")):
        reply = Mock(ok=ok, status=500, headers={})
        reply.json = AsyncMock(side_effect=ValueError)
        monkeypatch.setattr(api, "pyfetch", AsyncMock(return_value=reply))
        with pytest.raises(api.ResponseError, match=explanation):
            asyncio.run(api.api("/listings"))


def test_leave_confirmation_and_browser_back(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """編集・一度表示するキーを保護し、離脱を許可したときだけ別画面を読む。"""
    nav = portal_module("routing.portal_navigation")
    win = Mock()
    win.location.hash = "#/catalog"
    monkeypatch.setattr(nav, "window", win)
    refresh = AsyncMock()
    monkeypatch.setattr(nav, "load", refresh)
    nav.ctx.update(loaded_hash="#/keys", issued_key="one-time")
    win.confirm.return_value = False
    asyncio.run(nav.history_changed())
    win.history.pushState.assert_called_once_with(None, "", "#/keys")
    win.portalUX.loading.assert_not_called()
    refresh.assert_not_awaited()
    event = Mock()
    nav.before_unload(event)
    event.preventDefault.assert_called_once()
    assert event.returnValue == ""
    nav.ctx.pop("issued_key")
    nav.ctx["editor_dirty"] = True
    win.confirm.return_value = True
    asyncio.run(nav.history_changed())
    refresh.assert_awaited_once()
    assert "editor_dirty" not in nav.ctx
    event = Mock()
    nav.before_unload(event)
    event.preventDefault.assert_not_called()
    nav.ctx["loaded_hash"] = win.location.hash
    asyncio.run(nav.history_changed())
    assert refresh.await_count == 2
    win.portalUX.loading.assert_called_once_with()


@pytest.mark.parametrize(
    ("status", "destination", "retry"),
    [
        pytest.param(
            503,
            "#/inquiries",
            True,
            id="moved",
            marks=pytest.mark.case_detail("移動前のタブの取得失敗を受けて問い合わせを読み込む"),
        ),
        pytest.param(
            503,
            "#/mine",
            False,
            id="current",
            marks=pytest.mark.case_detail("現在のタブの取得失敗は画面へ伝える"),
        ),
        pytest.param(
            401,
            "#/inquiries",
            False,
            id="expired",
            marks=pytest.mark.case_detail("タブを切り替えた後も認証切れを通知する"),
        ),
    ],
)
def test_navigation_error_after_switch(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, status: int, destination: str, retry: bool
) -> None:
    """古いタブの取得失敗後は最新URLを読み、現在の失敗と認証切れは呼び出し側へ返す。"""
    nav = portal_module("routing.portal_navigation")
    window = Mock()
    window.location.hash = "#/mine"
    monkeypatch.setattr(nav, "window", window)
    visited: list[str] = []

    async def read(*, restore_history: bool) -> None:
        assert restore_history
        visited.append(window.location.hash)
        if len(visited) == 1:
            window.location.hash = destination
            raise nav.client.ResponseError("取得失敗", status=status)

    monkeypatch.setattr(nav, "load", read)
    if retry:
        asyncio.run(nav.history_changed())
        assert visited == ["#/mine", "#/inquiries"]
    else:
        with pytest.raises(nav.client.ResponseError, match="取得失敗"):
            asyncio.run(nav.history_changed())
        assert visited == ["#/mine"]


def test_shared_catalog_url_and_page_limits(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """共有URLの条件を復元し、負数・全角数字・過大な桁数のページは先頭に戻す。"""
    nav = portal_module("routing.portal_navigation")
    nav.ctx["me"] = {"subject": "reader"}
    win = SimpleNamespace(location=SimpleNamespace(hash=""))
    monkeypatch.setattr(nav, "window", win)
    monkeypatch.setattr(nav, "route", lambda: "catalog")
    monkeypatch.setattr(nav, "resolve", lambda page: None)
    monkeypatch.setattr(nav.session_api, "me", AsyncMock(return_value=nav.ctx["me"]))
    monkeypatch.setattr(nav.messages_api, "unread", AsyncMock(return_value={"unread": 2}))
    for value, expected in (("3", 3), ("-1", 1), ("１２", 1), ("123456789", 1), ("0", 1)):
        win.location.hash = "#/catalog?q=abc&tag=tag&environment=production&page=" + value
        asyncio.run(nav.load())
        assert nav.ctx["page"] == expected
        assert (nav.ctx["query"], nav.ctx["tag"], nav.ctx["env"]) == ("abc", "tag", "production")
    action = portal_module("actions.catalog")
    turn = AsyncMock()
    monkeypatch.setattr(action, "turn_page", turn)
    monkeypatch.setattr(action, "route", lambda: "catalog")
    asyncio.run(action.clear_search("catalog"))
    turn.assert_awaited_with("catalog", 1)
    assert not any(action.ctx[k] for k in ("tag", "query", "env"))


def test_body_samples_follow_openapi(portal_module: Module) -> None:
    """明示例の優先順位と、オブジェクト・配列・数値・列挙・再帰スキーマの例を確かめる。"""
    sample = portal_module("components.api_docs").body_example
    props = {
        "items": {"type": "array", "items": {"type": ["null", "integer"], "minimum": 3}},
        "enabled": {"type": "boolean"},
        "status": {"enum": ["open", "closed"]},
        "label": {"default": "既定"},
        "constant": {"const": 4},
        "memo": {"type": "string"},
        "other": {},
        "empty": {"type": ["null"]},
    }
    schema = {"type": "object", "properties": props}
    assert sample({}, {"schema": schema}) == {
        "items": [3],
        "enabled": False,
        "status": "open",
        "label": "既定",
        "constant": 4,
        "memo": "",
        "other": {},
        "empty": None,
    }
    assert sample({}, {"schema": schema, "example": []}) == []
    assert sample({}, {"examples": {"external": {}, "local": {"value": 0}}}) == 0
    assert sample({}, {"schema": {"examples": [False]}}) is False
    ref = {"$ref": "#/components/schemas/Tree"}
    tree = {"type": "array", "items": ref}
    assert sample({"components": {"schemas": {"Tree": tree}}}, {"schema": ref}) == [[[[[[[None]]]]]]]


def test_refresh_keeps_only_same_user_draft(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """再描画では欄のエラーを保持し、セッション切れの下書きは元の利用者だけに戻す。"""
    ui = portal_module("runtime.portal_ui")
    browser = Mock()
    snapshot = SimpleNamespace(hash="#/edit/sample")
    browser.capture.return_value = snapshot
    monkeypatch.setattr(
        ui, "window", SimpleNamespace(location=SimpleNamespace(hash=snapshot.hash), portalUX=browser)
    )
    monkeypatch.setattr(ui, "document", Mock())
    redraw = Mock()
    monkeypatch.setattr(ui, "render", redraw)
    monkeypatch.setattr(ui.client, "report", Mock())
    store = Mock()
    monkeypatch.setattr(ui.client, "store", store)
    button = Mock()

    async def invalid() -> None:
        raise ui.client.FieldError({"name": "入力してください"})

    async def expired() -> None:
        raise ui.client.ResponseError("セッションの有効期限が切れました")

    store.getItem.return_value = "valid"
    asyncio.run(ui.run(invalid, trigger=button))
    browser.feedback.assert_called_once_with(button, "入力してください")
    assert '"name": "入力してください"' in browser.fields.call_args.args[1]
    assert not button.disabled
    redraw.assert_not_called()
    for subject in ("alice", "other"):
        ui.ctx.update(me={"subject": "alice"}, editor_dirty=True)
        store.getItem.return_value = None
        asyncio.run(ui.run(expired, trigger=button))
        assert ui.ctx["editor_draft"] == ("alice", snapshot)
        assert ui.ctx["me"] is None
        ui.ctx["me"] = {"subject": subject}
        browser.restore.reset_mock()
        asyncio.run(ui.run(AsyncMock()))
        assert "editor_draft" not in ui.ctx
        restored = [args.args[1] for args in browser.restore.call_args_list]
        assert restored == ([True, False] if subject == "alice" else [False])


def test_queue_keeps_download_on_same_screen(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """更新後の一覧ではダウンロードを続け、移動前の画面に属する操作は理由を表示して終了する。"""
    ui = portal_module("runtime.portal_ui")
    location = SimpleNamespace(hash="#/logs")
    browser = Mock()
    monkeypatch.setattr(ui, "window", SimpleNamespace(location=location, portalUX=browser))
    monkeypatch.setattr(ui, "document", Mock())
    monkeypatch.setattr(ui, "render", Mock())

    async def sequential(destination: str) -> int:
        location.hash = "#/logs"
        started, finish = asyncio.Event(), asyncio.Event()

        async def refresh() -> None:
            started.set()
            await finish.wait()
            location.hash = destination

        active = asyncio.create_task(ui.run(refresh))
        await started.wait()
        download = AsyncMock()
        queued = asyncio.create_task(ui.run(download, trigger=SimpleNamespace(isConnected=False)))
        await asyncio.sleep(0)
        download.assert_not_awaited()
        finish.set()
        await asyncio.gather(active, queued)
        return download.await_count

    assert asyncio.run(sequential("#/logs")) == 1
    assert asyncio.run(sequential("#/catalog")) == 0
    assert "もう一度操作" in browser.feedback.call_args.args[1]


def test_navigation_restores_search_and_warns_on_secret(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ナビと横断検索では端末幅に応じてメニューを閉じ、確認中はURLを変更しない。"""
    nav = portal_module("routing.portal_navigation")
    win = Mock()
    win.matchMedia.return_value.matches = True
    monkeypatch.setattr(nav, "window", win)
    monkeypatch.setattr(nav, "route", lambda: "keys")
    refresh = AsyncMock()
    monkeypatch.setattr(nav, "load", refresh)
    nav.ctx.update(issued_key="issued", nav_open=True)
    win.confirm.return_value = False
    asyncio.run(nav.go("catalog", query="配送"))
    refresh.assert_not_awaited()
    win.history.pushState.assert_not_called()
    win.confirm.return_value = True
    asyncio.run(nav.go("catalog", query="配送"))
    assert nav.ctx["query"] == "配送" and not nav.ctx["nav_open"]
    win.portalUX.loading.assert_called_once()
    assert win.history.pushState.call_args.args[-1].startswith("#/catalog?q=")
    win.scrollTo.assert_called_once_with(0, 0)


def test_catalog_status_uses_only_active_requests(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """取り消した利用権を一覧バッジから除外し、提供一覧や検索0件では申請を読み込まない。"""
    action = portal_module("actions.catalog")
    location = SimpleNamespace(hash="#/catalog")
    monkeypatch.setattr(portal_module("js").window, "location", location, raising=False)
    action.ctx.update(page=1, query="", env="", tag="")
    response = {"items": [{"id": "one"}], "page": 1, "page_size": 12, "total": 1}
    monkeypatch.setattr(action.products_api, "catalog", AsyncMock(return_value=response))
    grants = AsyncMock(
        return_value=[{"asset_id": "one", "status": s} for s in ("approved", "pending", "revoked")]
    )
    monkeypatch.setattr(action.access, "request_list", grants)
    asyncio.run(action.load_catalog("catalog"))
    assert action.ctx["catalog_status"] == {"one": {"approved", "pending"}}
    location.hash = "#/inventory"
    asyncio.run(action.load_catalog("inventory"))
    assert action.ctx["catalog_status"] == {}
    location.hash = "#/catalog"
    response.update(items=[], total=0)
    asyncio.run(action.load_catalog("catalog"))
    assert action.ctx["rows"] == []
    response.update(items=[{"id": "one"}], total=1, statuses={"one": ["approved"]})
    asyncio.run(action.load_catalog("catalog"))
    assert action.ctx["catalog_status"] == {"one": {"approved"}}
    grants.assert_awaited_once()


@pytest.mark.parametrize(
    ("screen", "status"),
    [
        pytest.param(
            "inventory",
            None,
            id="inventory-network",
            marks=pytest.mark.case_detail("提供一覧の通信に失敗"),
        ),
        pytest.param(
            "inventory",
            503,
            id="inventory-server",
            marks=pytest.mark.case_detail("提供一覧の一時障害"),
        ),
        pytest.param(
            "catalog",
            None,
            id="catalog-network",
            marks=pytest.mark.case_detail("公開カタログの通信に失敗"),
        ),
        pytest.param(
            "catalog",
            503,
            id="catalog-server",
            marks=pytest.mark.case_detail("公開カタログの一時障害"),
        ),
    ],
)
def test_catalog_replays_the_same_read(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch, status: int | None, screen: str
) -> None:
    """取得失敗後は旧行・件数を使わず、同じ条件で取得できた結果だけを表示に渡す。"""
    action = portal_module("actions.catalog")
    location = SimpleNamespace(hash=f"#/{screen}?q=%E6%9C%AD%E5%B9%8C&page=3")
    monkeypatch.setattr(portal_module("js").window, "location", location, raising=False)
    current = {"page": 3, "query": "札幌", "env": "sandbox", "tag": "配送", "size": 24}
    action.ctx.update(**current, rows=[{"id": "old-result"}], total=60, available_tags=["以前のタグ"])
    catalog = AsyncMock(
        side_effect=[
            action.client.ResponseError("一時的に取得できない", status=status),
            {"items": [{"id": "refreshed"}], "total": 61, "page": 3, "page_size": 24, "statuses": {}},
        ]
    )
    monkeypatch.setattr(action.products_api, "catalog", catalog)
    asyncio.run(action.load_catalog(screen))
    assert action.ctx["catalog_load_failed"] == screen
    assert action.ctx["rows"] == [] and action.ctx["total"] == 0
    assert all(action.ctx[key] == value for key, value in current.items())
    asyncio.run(action.load_catalog(screen))
    assert not action.ctx.get("catalog_load_failed")
    assert action.ctx["rows"] == [{"id": "refreshed"}] and action.ctx["total"] == 61
    assert catalog.await_count == 2 and catalog.await_args_list[0] == catalog.await_args_list[1]
    assert catalog.await_args is not None
    assert catalog.await_args.args == (
        {
            "inventory": str(screen == "inventory").lower(),
            "page": 3,
            "q": "札幌",
            "size": 24,
            "environment": "sandbox",
            "tag": "配送",
        },
    )


def test_catalog_does_not_treat_authentication_or_permission_as_an_outage(
    portal_module: Module, monkeypatch: pytest.MonkeyPatch
) -> None:
    """カタログと提供一覧の認証・権限・入力エラーは従来どおり共通処理へ返す。"""
    action = portal_module("actions.catalog")
    action.ctx.update(page=1, query="", env="", tag="")
    location = SimpleNamespace(hash="")
    monkeypatch.setattr(portal_module("js").window, "location", location, raising=False)
    for screen in ("inventory", "catalog"):
        location.hash = "#/" + screen
        for code in (401, 403, 422):
            original = action.client.ResponseError("取得できない", status=code)
            monkeypatch.setattr(action.products_api, "catalog", AsyncMock(side_effect=original))
            with pytest.raises(action.client.ResponseError) as error:
                asyncio.run(action.load_catalog(screen))
            assert error.value is original
            assert not action.ctx.get("catalog_load_failed")


def test_param_examples_and_enums(portal_module: Module) -> None:
    """列挙値と選択前の空欄を描画し、数値のパス例も入力例として示す。"""
    from test_components import render

    docs = portal_module("components.api_docs")
    _, dom = render(
        docs.input_param,
        {},
        {"name": "state", "in": "query", "schema": {"enum": ["発行", "取消"]}},
        "state",
    )
    values = [opt.getAttribute("value") for opt in dom.getElementsByTagName("option")]
    assert values == ["", "発行", "取消"]
    _, dom = render(
        docs.input_param,
        {},
        {"name": "id", "in": "path", "schema": {"type": "integer", "example": 42}},
        "key",
    )
    assert dom.getElementsByTagName("input")[0].getAttribute("placeholder") == "42"
    assert dom.getElementsByTagName("button")


def test_graded_page_numbers(portal_module: Module) -> None:
    """両端と近傍を残し、遠方の候補数は桁数に応じて増える。"""
    numbers = portal_module("components.pagination").page_numbers
    assert numbers(1, 1) == [1]
    assert numbers(1, 40) == [1, 2, 3, 4, 10, 20, 30, 40]
    assert numbers(1, 47)[-1] == 47
    for current in (1, 39, 999995, 1000000):
        pages = numbers(current, 1000000)
        assert pages == sorted(set(pages))
        assert pages[0] == 1 and pages[-1] == 1000000
        assert set(range(max(1, current - 3), min(1000000, current + 3) + 1)) <= set(pages)
        assert len(pages) < 50
