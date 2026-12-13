"""ブラウザーでポータルを起動する。"""

from __future__ import annotations

import asyncio

from apis import client
from apis import messages as messages_api
from apis import session as session_api
from apis.invocation import fetch
from js import document, window
from pyodide.ffi.wrappers import add_event_listener
from routing.portal_navigation import before_unload, history_changed
from routing.portal_navigation import load as load
from runtime.portal_session import refresh_session
from runtime.portal_shell import Portal, adapt_navigation
from runtime.portal_ui import action, app, ctx, expire_session, render, run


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
    client.prefix = (await (await fetch("/entry.json")).json())["api_prefix"]
    ctx["config"] = await session_api.config()
    await client.callback(ctx["config"])
    if client.store.getItem("access"):
        await refresh_session()


app.page()(Portal)
add_event_listener(window.matchMedia("(max-width: 780px)"), "change", adapt_navigation)
add_event_listener(window, "popstate", action(history_changed))
add_event_listener(window, "beforeunload", before_unload)
render()
asyncio.ensure_future(run(start))

asyncio.ensure_future(poll_badge())
