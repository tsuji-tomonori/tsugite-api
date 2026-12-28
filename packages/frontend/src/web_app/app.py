"""ブラウザーでポータルを起動する。"""

from __future__ import annotations

import asyncio
from typing import Any

from apis import client
from apis import messages as messages_api
from apis import session as session_api
from apis.invocation import fetch
from components.guide_video import player
from js import document, window
from pyodide.ffi.wrappers import add_event_listener
from routing.portal_navigation import before_unload, history_changed
from routing.portal_navigation import load as load
from runtime.portal_session import refresh_session
from runtime.portal_shell import Portal, adapt_navigation
from runtime.portal_ui import action, app, ctx, discard_grant_comparison, expire_session, render, run


async def poll_badge() -> None:
    """画面が表示されている間に未読件数を更新する。"""
    while True:
        await asyncio.sleep(30)
        if not ctx["me"] or ctx["busy"] or document.hidden:
            continue
        user = ctx["me"]
        try:
            counts = await messages_api.unread()
        except Exception as exc:
            if ctx["me"] is user and not ctx["busy"] and not client.store.getItem("access"):
                expire_session(window.portalUX.capture())
                ctx.update(message=str(exc), error=True)
                render()
            continue
        if ctx["me"] is not user or ctx["busy"]:
            continue
        count = counts["unread"]
        pending = counts.get("actionable", 0)
        ctx.update(badge=count, actionable=pending)
        for name, text in (
            ("home-unread", str(count)),
            ("home-actionable", str(pending)),
            ("task-count", str(pending) if pending else ""),
            ("actionable-count", f"要対応{pending}" if pending else ""),
        ):
            if node := document.getElementById(name):
                node.textContent = text
        if indicator := document.getElementById("unread-count"):
            indicator.textContent = str(count) if count else ""
            indicator.parentElement.setAttribute(
                "aria-label", f"通知を開く（未読{count}件、要対応{pending}件）"
            )


async def start() -> None:
    """表示モードと認証状態を復元する。"""
    document.documentElement.setAttribute(
        "data-mode", window.localStorage.getItem("visual-mode") or "auto"
    )
    entry = await (await fetch("/entry.json")).json()
    client.prefix = entry["api_prefix"]
    client.guide_revision = str(entry.get("guide_revision", ""))
    ctx["config"] = await session_api.config()
    await client.callback(ctx["config"])
    if client.store.getItem("access"):
        await refresh_session()


def discard_hidden_comparison(event: Any) -> None:
    """復元可能なタブを閉じる前に、現在の共有利用権の確認画面を破棄する。"""
    player.close()
    if discard_grant_comparison():
        ctx["managed_grants_restore"] = True


def restore_hidden_comparison(event: Any) -> None:
    """履歴キャッシュから戻るときは、以前の利用権を出さず通常の読取に戻る。"""
    if ctx.pop("managed_grants_restore", False) and event.persisted:
        action(history_changed)(event)


def grant_history_departure(event: Any) -> None:
    """共通の非同期履歴処理を待つ前に、開いている比較の世代を終了する。"""
    player.close()
    discard_grant_comparison()


app.page()(Portal)
add_event_listener(window.matchMedia("(max-width: 780px)"), "change", adapt_navigation)
add_event_listener(window, "popstate", grant_history_departure)
add_event_listener(window, "popstate", action(history_changed))
add_event_listener(window, "pagehide", discard_hidden_comparison)
add_event_listener(window, "pageshow", restore_hidden_comparison)
add_event_listener(window, "beforeunload", before_unload)
render()
asyncio.ensure_future(run(start))

asyncio.ensure_future(poll_badge())
