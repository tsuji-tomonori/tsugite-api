"""要件「ポータルにログインできる」「通知を配信できる」で、起動と個人別の未読表示を検証する。"""

import asyncio
import sys
from collections.abc import Coroutine
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, Mock

import pytest
from test_required_guide import PortalModule, profile
from test_required_guide_navigation import CONFIG


@pytest.fixture
def browser_app(portal_module: PortalModule, monkeypatch: pytest.MonkeyPatch) -> Any:
    import js

    ui = portal_module("runtime.portal_ui")
    monkeypatch.setattr(ui.app, "mount", Mock())
    monkeypatch.setattr(js.window, "matchMedia", Mock(), raising=False)
    wrappers = SimpleNamespace(add_event_listener=Mock())
    monkeypatch.setitem(sys.modules, "pyodide.ffi.wrappers", wrappers)

    def skip_background_start(coro: Coroutine[Any, Any, Any]) -> None:
        coro.close()

    with monkeypatch.context() as temporary:
        temporary.setattr(asyncio, "ensure_future", skip_background_start)
        app = portal_module("app")
    window = Mock()
    window.localStorage.getItem.return_value = None
    monkeypatch.setattr(app, "window", window)
    monkeypatch.setattr(app, "document", window.document)
    return app


@pytest.mark.parametrize(
    "stored_session",
    [
        pytest.param(
            None,
            id="signed-out",
            marks=pytest.mark.case_detail("未ログインなら本人の情報を要求せずログイン設定を取得する。"),
        ),
        pytest.param(
            "example-session",
            id="signed-in",
            marks=pytest.mark.case_detail("既存のログインがあれば本人の情報を更新する。"),
        ),
    ],
)
def test_start_loads_portal_configuration_and_restores_a_session(
    browser_app: Any,
    monkeypatch: pytest.MonkeyPatch,
    stored_session: str | None,
) -> None:
    """起動時に配備されたAPIの入口と設定を読み込み、保存済みのログインがある場合に本人を取得する。"""
    entry = Mock(json=AsyncMock(return_value={"api_prefix": "/api"}))
    monkeypatch.setattr(browser_app, "fetch", AsyncMock(return_value=entry))
    monkeypatch.setattr(browser_app.session_api, "config", AsyncMock(return_value=CONFIG))
    monkeypatch.setattr(browser_app.client, "callback", AsyncMock())
    store = Mock()
    store.getItem.return_value = stored_session
    monkeypatch.setattr(browser_app.client, "store", store)
    monkeypatch.setattr(browser_app, "refresh_session", AsyncMock())
    asyncio.run(browser_app.start())
    assert browser_app.ctx["config"] == CONFIG
    assert browser_app.ctx["busy"] is False
    browser_app.fetch.assert_awaited_once_with("/entry.json")
    browser_app.session_api.config.assert_awaited_once()
    assert browser_app.refresh_session.await_count == int(stored_session is not None)


def test_notification_poll_updates_signed_in_readers_badge(
    browser_app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """未読件数の更新でログイン中の利用者のベルに最新の件数を反映する。"""
    monkeypatch.setitem(browser_app.ctx, "me", profile())
    monkeypatch.setitem(browser_app.ctx, "badge", 0)
    monkeypatch.setitem(browser_app.ctx, "busy", False)
    browser_app.document.hidden = False
    browser_app.document.visibilityState = "visible"
    nodes = {
        name: Mock()
        for name in ("unread-count", "actionable-count", "home-unread", "home-actionable", "task-count")
    }
    browser_app.document.getElementById.side_effect = nodes.get
    monkeypatch.setattr(
        browser_app.messages_api, "unread", AsyncMock(return_value={"unread": 3, "actionable": 7})
    )
    monkeypatch.setattr(asyncio, "sleep", AsyncMock(side_effect=[None, asyncio.CancelledError()]))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(browser_app.poll_badge())
    assert (browser_app.ctx["badge"], browser_app.ctx["actionable"]) == (3, 7)
    assert nodes["unread-count"].textContent == "3"
    assert nodes["actionable-count"].textContent == "要対応7"
    assert nodes["task-count"].textContent == "7", "[task-menu-count]"
    assert nodes["home-unread"].textContent == "3"
    assert nodes["home-actionable"].textContent == "7", "[home-actionable-count]"


def test_old_poll_cannot_update_new_session(browser_app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """通知の取得中に利用者が替わったら、元の利用者の件数を表示しない。"""
    browser_app.ctx.update(me=profile(), badge=1, actionable=2)
    browser_app.document.hidden = False

    async def delayed() -> dict[str, int]:
        browser_app.ctx["me"] = {**profile(), "subject": "other"}
        return {"unread": 9, "actionable": 4}

    monkeypatch.setattr(browser_app.messages_api, "unread", delayed)
    monkeypatch.setattr(asyncio, "sleep", AsyncMock(side_effect=[None, asyncio.CancelledError()]))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(browser_app.poll_badge())
    assert (browser_app.ctx["badge"], browser_app.ctx["actionable"]) == (1, 2)
    browser_app.document.getElementById.assert_not_called()


def test_poll_expiry_hides_navigation_and_keeps_draft(
    browser_app: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """定期更新でセッション切れが判明したら、本人の下書きとURLを残してログイン画面へ戻す。"""
    browser_app.ctx.update(me=profile(), editor_dirty=True, nav_open=True, badge=3, actionable=2)
    browser_app.document.hidden = False
    browser_app.window.location.hash = "#/edit/example"
    store = Mock()
    store.getItem.return_value = None
    monkeypatch.setattr(browser_app.client, "store", store)
    monkeypatch.setattr(browser_app, "render", Mock())
    error = browser_app.client.ResponseError("再ログインしてください", status=401)
    monkeypatch.setattr(browser_app.messages_api, "unread", AsyncMock(side_effect=error))
    monkeypatch.setattr(asyncio, "sleep", AsyncMock(side_effect=[None, asyncio.CancelledError()]))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(browser_app.poll_badge())
    assert browser_app.ctx["me"] is None and not browser_app.ctx.get("nav_open")
    assert browser_app.ctx["editor_draft"] == (
        "guide-reader",
        browser_app.window.portalUX.capture.return_value,
    )
    assert browser_app.window.location.hash == "#/edit/example"
    assert browser_app.ctx["message"] == str(error)
    browser_app.render.assert_called_once_with()


@pytest.mark.parametrize(
    ("authenticated", "hidden"),
    [
        pytest.param(
            False,
            False,
            id="signed-out",
            marks=pytest.mark.case_detail("未ログインなら利用者個人の未読件数を取りに行かない。"),
        ),
        pytest.param(
            True,
            True,
            id="hidden",
            marks=pytest.mark.case_detail("バックグラウンドの画面では未読表示の取得を待つ。"),
        ),
    ],
)
def test_only_a_visible_authenticated_screen_polls_personal_notices(
    browser_app: Any,
    monkeypatch: pytest.MonkeyPatch,
    authenticated: bool,
    hidden: bool,
) -> None:
    """未ログインまたはページが非表示のとき、ベルの個人別件数の更新を待機する。"""
    monkeypatch.setitem(browser_app.ctx, "me", profile() if authenticated else None)
    browser_app.document.hidden = hidden
    browser_app.document.visibilityState = "hidden" if hidden else "visible"
    fetch = AsyncMock(return_value={"unread": 1})
    monkeypatch.setattr(browser_app.messages_api, "unread", fetch)
    monkeypatch.setattr(asyncio, "sleep", AsyncMock(side_effect=[None, asyncio.CancelledError()]))
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(browser_app.poll_badge())
    fetch.assert_not_awaited()
