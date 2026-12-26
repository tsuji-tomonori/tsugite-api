"""ポータルへのログイン状態を管理する。"""

from __future__ import annotations

import asyncio
from copy import deepcopy
from urllib.parse import quote, urlencode

from actions.profile import load_header_name
from apis import client
from apis import session as session_api
from js import window
from routing.portal_navigation import can_leave, go, load

from runtime.portal_ui import INITIAL_STATE, ctx, route, value


async def refresh_session() -> None:
    """利用者情報を再取得して画面を更新する。"""
    ctx.pop("header_name", None)
    ctx["me"] = await session_api.me()
    if "profile" in ctx["me"].get("allowed_screens", ()) and route() != "profile":
        await asyncio.gather(load(), load_header_name())
    else:
        await load()


async def login(persona: str) -> None:
    """指定したデモ利用者でセッションを開く。"""
    token = await session_api.demo(persona)
    client.store.setItem("access", token["access_token"])
    await refresh_session()


async def logout() -> None:
    """セッションを破棄してログイン画面へ戻る。"""
    if not can_leave():
        return
    portal_login = client.store.getItem("portal_login")
    client.store.removeItem("portal_login")
    client.store.removeItem("access")
    config = ctx["config"]
    ctx.clear()
    ctx.update(deepcopy(INITIAL_STATE), config=config)
    if not config["demo"]:
        try:
            await client.api("/auth/session", "DELETE")
        finally:
            await go("home")
    else:
        await go("home")
    if not config["demo"] and not portal_login:
        window.location.assign(
            ctx["config"]["domain"]
            + "/logout?"
            + urlencode(
                {
                    "client_id": ctx["config"]["client_id"],
                    "logout_uri": str(window.location.origin) + "/",
                }
            )
        )


async def login_member() -> None:
    """入力したメールアドレスでデモログインする。"""
    await login(quote(value("login-email").lower(), safe=""))
