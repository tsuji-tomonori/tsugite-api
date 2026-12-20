"""問い合わせの送受信とページ移動を扱う。"""

from __future__ import annotations

from typing import Any

from apis import client
from apis import messages as messages_api
from apis.messages import post_inquiry
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, route_params, value


async def inquiry_page(incoming: bool, offset: int) -> None:
    """自分の履歴と受信一覧を切り替える。"""
    ctx.update(inquiry_incoming=incoming, inquiry_offset=offset)
    await load()


async def submit_inquiry() -> None:
    """問い合わせを送り受付結果を表示する。"""
    state: dict[str, Any] = ctx["inquiry_form"]
    receipt = await post_inquiry(state, value("inquiry-question"))
    if ctx.get("inquiry_form") is state:
        ctx.update(inquiry_receipt=receipt, inquiry_incoming=False, inquiry_offset=0)
        await go("inquiries")


async def reply_inquiry(key: str) -> None:
    """選択した問い合わせに回答する。"""
    answer = value("reply-" + key)
    if len(answer) < 2:
        raise client.InputError("回答を入力してください")
    try:
        await messages_api.reply(key, {"answer": answer})
    except client.ResponseError as error:
        if error.status != 409:
            raise
        try:
            await load()
        except client.ResponseError:
            raise error from None
        if not any(
            row["inquiry_id"] == key and row["answer"] is not None for row in ctx.get("inquiries", ())
        ):
            raise
        ctx.update(message="すでに回答済みです。先に確定した回答を表示しました。", error=True)
    else:
        await load()


async def load_inquiries(_page: str) -> None:
    """表示中の問い合わせ一覧を取得する。"""
    scope = route_params().get("scope")
    if scope in ("incoming", "mine") or "inquiry_incoming" not in ctx:
        ctx["inquiry_incoming"] = scope != "mine" and bool((ctx.get("me") or {}).get("admin"))
    params = {
        "incoming": str(ctx.get("inquiry_incoming", False)).lower(),
        "offset": ctx.get("inquiry_offset", 0),
        "numbered": "true",
    }
    ctx["inquiries"] = await messages_api.inquiries(params)


async def change_scope() -> None:
    """表示対象を切り替え、先頭の問い合わせから取得する。"""
    ctx["inquiry_offset"] = 0
    await go("inquiries?scope=" + ("incoming" if value("inquiry-scope") == "incoming" else "mine"))
