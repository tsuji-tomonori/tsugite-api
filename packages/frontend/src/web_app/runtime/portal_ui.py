"""画面状態と非同期イベントを管理する。"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from copy import deepcopy
from typing import Any
from urllib.parse import parse_qs

from apis import client
from js import document, window
from puepy import Application

from runtime.console_path import clear_path_handoff


class PortalApplication(Application):
    def handle_error(self, exception: Exception) -> None:
        """描画エラーを記録してフレームワークに渡す。"""
        client.report(exception, "render")
        return super().handle_error(exception)


app = PortalApplication()

ctx: dict[str, Any] = {
    "config": None,
    "me": None,
    "rows": [],
    "detail": None,
    "message": "",
    "error": False,
    "busy": False,
    "query": "",
    "tag": "",
    "available_tags": [],
    "filters": {
        "hours": "24",
        "minutes": "60",
        "measure": "calls",
        "unit": "",
        "asset": "",
        "project": "",
        "env": "",
        "status": "",
        "start": "",
        "end": "",
    },
    "badge": 0,
    "page": 1,
    "env": "",
    "audit_id": "",
    "audit_action": "",
    "audit_offset": 0,
}


INITIAL_STATE = deepcopy(ctx)


def viewer() -> str | None:
    """画面の追跡ログに付ける利用者を取得する。"""
    return (ctx.get("me") or {}).get("subject")


client.viewer = viewer


def value(name: str) -> str:
    """入力値の前後の空白を除いて取得する。"""
    return str(document.getElementById(name).value).strip()


def route() -> str:
    """現在の画面パスを返す。"""
    path = str(window.location.hash).lstrip("#/") or "home"
    clean = path.partition("?")[0]
    return (
        clean
        if clean.split("/", 1)[0]
        in (
            "catalog",
            "api",
            "members",
            "inventory",
            "console",
            "apply",
            "inquiries",
            "provider-inquiries",
            "tasks",
            "register",
            "inbox",
        )
        else path
    )


def route_params() -> dict[str, str]:
    """現在の画面に指定された条件を読み取る。"""
    raw = str(getattr(getattr(window, "location", None), "hash", ""))
    return {key: values[0] for key, values in parse_qs(raw.partition("?")[2]).items()}


def render() -> None:
    """ポータル全体を再描画する。"""
    app.mount("#app")


def action(fn: Callable[..., Awaitable[None]], *args: Any) -> Callable[[Any], None]:
    """クリックを非同期処理に結び付ける。"""

    def clicked(event: Any) -> None:
        if getattr(event.currentTarget, "tagName", "") == "A" and any(
            getattr(event, key, False) for key in ("ctrlKey", "metaKey", "shiftKey", "altKey")
        ):
            return
        event.preventDefault()
        trigger = event.currentTarget
        button = (
            trigger
            if getattr(trigger, "tagName", None) == "BUTTON"
            else getattr(event, "submitter", None)
        )
        asyncio.ensure_future(run(fn, *args, trigger=button))

    return clicked


def discard_grant_comparison() -> bool:
    """通常の画面を変えず、開いている利用権の比較だけを破棄する。"""
    ctx.pop("managed_grants_focus_return", None)
    page = ctx.pop("managed_grants_compare", None)
    if page is not None:
        page.dispose()
        return True
    return bool(ctx.get("managed_grants_needs_read"))


def expire_session(snapshot: Any) -> None:
    """再ログイン後に本人の入力だけを復元できるよう、現在の画面から利用者を外す。"""
    if ctx.get("editor_dirty") and snapshot and ctx.get("me"):
        ctx["editor_draft"] = (ctx["me"]["subject"], snapshot)
    discard_grant_comparison()
    ctx.pop("managed_grants_needs_read", None)
    clear_path_handoff(ctx)
    ctx.update(me=None, badge=0, actionable=0)
    ctx.pop("board", None)
    ctx.pop("keep_form", None)
    ctx.pop("nav_open", None)


async def run(fn: Callable[..., Awaitable[None]], *args: Any, trigger: Any = None) -> None:
    """操作中の表示・エラー・再描画を管理する。"""
    while ctx["busy"]:
        if ctx.get("active_action") == (fn, args):
            return
        original_hash = str(window.location.hash) if trigger is not None else ""
        await ctx["action_done"].wait()
        if trigger is not None and not trigger.isConnected:
            if original_hash == str(window.location.hash):
                trigger = None
                continue
            if browser := getattr(window, "portalUX", None):
                heading = document.querySelector(".content h1, .login h1")
                if heading:
                    browser.feedback(
                        heading, "画面が更新されました。内容を確認してもう一度操作してください。"
                    )
            return
    done = asyncio.Event()
    ctx.update(active_action=(fn, args), action_done=done)
    ctx.update(busy=True, message="", error=False)
    root = document.getElementById("app")
    if trigger is not None:
        trigger.setAttribute("aria-busy", "true")
    browser = getattr(window, "portalUX", None)
    snapshot = browser.capture() if browser else None
    restore_trigger = trigger is not None and trigger.matches(":focus")
    if trigger is not None:
        trigger.disabled = True
    root.setAttribute("aria-busy", "true")
    try:
        await fn(*args)
    except Exception as exc:
        client.report(exc, fn.__name__)
        ctx.update(message=str(exc), error=True)
        if (
            browser
            and snapshot is not None
            and snapshot.hash == str(window.location.hash)
            and trigger is not None
            and client.store.getItem("access")
        ):
            ctx["keep_form"] = True
            browser.feedback(trigger, str(exc))
            if isinstance(exc, client.FieldError):
                import json

                browser.fields(trigger, json.dumps(exc.fields, ensure_ascii=False))
        if not client.store.getItem("access"):
            expire_session(snapshot)
    finally:
        ctx["busy"] = False
        ctx.pop("active_action", None)
        ctx.pop("action_done", None)
        done.set()
        if trigger is not None:
            trigger.removeAttribute("aria-busy")
            trigger.disabled = False
        root.removeAttribute("aria-busy")
        if ctx.pop("keep_form", False):
            if restore_trigger and trigger.isConnected and document.activeElement.tagName == "BODY":
                trigger.focus()
        else:
            render()
            navigation_focus = ctx.pop("navigation_focus", None)
            if browser:
                draft = ctx.get("editor_draft")
                if draft and ctx.get("me"):
                    ctx.pop("editor_draft")
                    if draft[0] == ctx["me"]["subject"]:
                        browser.restore(draft[1], True)
                browser.restore(snapshot, False)
                if navigation_focus:
                    browser.focusNavigation(navigation_focus)


def role_title() -> str:
    """利用者の役割名を返す。"""
    me = ctx["me"]
    return "管理者" if me["admin"] else "監査担当" if me["auditor"] else "利用者"
