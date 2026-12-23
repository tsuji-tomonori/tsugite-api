"""問い合わせの送受信とページ移動を扱う。"""

from __future__ import annotations

from re import fullmatch
from typing import Any
from urllib.parse import urlencode

from apis import client
from apis import messages as messages_api
from apis.messages import post_inquiry
from js import window
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, route_params, value


def own_inquiries_path(offset: int, selected: str = "") -> str:
    """本人の一覧位置と選択中の受付をURLに保つ。"""
    return inquiry_selection_path(False, offset, selected)


def inquiry_selection_path(incoming: bool, offset: int, selected: str = "") -> str:
    """表示対象の切り替えとページ移動でも受付の文脈を保つ。"""
    params = {"scope": "incoming" if incoming else "mine", "offset": str(offset)}
    if selected and fullmatch(r"[0-9a-f]{32}", selected):
        params["selected"] = selected
    return "inquiries?" + urlencode(params)


def inquiry_view_key() -> tuple[str, str, bool] | None:
    """画面、本人、管理者権限が一致する場合にだけ応答を使う。"""
    user = ctx.get("me") or {}
    subject, admin = user.get("subject"), user.get("admin")
    if not isinstance(subject, str) or not subject or not isinstance(admin, bool):
        return None
    return str(window.location.hash), subject, admin


def visible_inquiry_rows() -> list[dict[str, Any]] | None:
    """現在の画面に対応する取得済みの行を返す。"""
    key = inquiry_view_key()
    if key is not None and ctx.get("inquiry_view") == key:
        return ctx.get("inquiries")
    return None


def own_inquiry_row(key: str) -> dict[str, Any] | None:
    """現在の本人ページから選べる受付だけを取り出す。"""
    if ctx.get("inquiry_incoming") or not fullmatch(r"[0-9a-f]{32}", key):
        return None
    return next(
        (
            row
            for row in (visible_inquiry_rows() or [])[:20]
            if row["inquiry_id"] == key and row.get("own")
        ),
        None,
    )


async def show_own_inquiry(offset: int, key: str) -> None:
    """同じページにある本人の受付を開く。"""
    if offset != ctx.get("inquiry_offset") or own_inquiry_row(key) is None:
        return
    path = own_inquiries_path(offset, key)
    await go(path)
    if str(window.location.hash) == "#/" + path and own_inquiry_row(key) is not None:
        ctx["navigation_focus"] = "own-inquiry-detail"


async def return_to_own_inquiries(offset: int, key: str) -> None:
    """一覧の同じページと、残っている場合は元の選択操作へ戻る。"""
    if route_params().get("selected") != key or own_inquiry_row(key) is None:
        return
    path = own_inquiries_path(offset)
    await go(path)
    if str(window.location.hash) == "#/" + path and own_inquiry_row(key) is not None:
        ctx["navigation_focus"] = "own-inquiry-row:" + key


def incoming_inquiry_row(key: str) -> dict[str, Any] | None:
    """管理者が運営あての現在ページで取得した受付だけを選択可能にする。"""
    if not ctx.get("inquiry_incoming") or not (ctx.get("me") or {}).get("admin"):
        return None
    if not fullmatch(r"[0-9a-f]{32}", key):
        return None
    return next(
        (row for row in (visible_inquiry_rows() or [])[:20] if row["inquiry_id"] == key),
        None,
    )


async def select_incoming_inquiry(offset: int, key: str) -> None:
    """運営あての現在ページで選んだ受付だけを開く。"""
    if offset == ctx.get("inquiry_offset") and incoming_inquiry_row(key) is not None:
        path = inquiry_selection_path(True, offset, key)
        await go(path)
        if str(window.location.hash) == "#/" + path and incoming_inquiry_row(key) is not None:
            ctx["navigation_focus"] = "incoming-inquiry-detail"


async def return_to_incoming_inquiries(offset: int, key: str) -> None:
    """選択を解除して、運営あての同じページに戻る。"""
    if route_params().get("selected") == key and incoming_inquiry_row(key) is not None:
        path = inquiry_selection_path(True, offset)
        await go(path)
        if str(window.location.hash) == "#/" + path and incoming_inquiry_row(key) is not None:
            ctx["navigation_focus"] = "incoming-inquiry-row:" + key


async def inquiry_page(incoming: bool, offset: int) -> None:
    """現在表示中の対象のページを移動する。"""
    if incoming != ctx.get("inquiry_incoming") or visible_inquiry_rows() is None:
        return
    if not incoming:
        await go(own_inquiries_path(offset))
        return
    ctx["inquiry_offset"] = offset
    if route_params().get("selected"):
        await go(inquiry_selection_path(True, offset))
    else:
        await load()


async def submit_inquiry() -> None:
    """問い合わせを送り受付結果を表示する。"""
    state: dict[str, Any] = ctx["inquiry_form"]
    title = value("inquiry-title").strip()
    receipt = await post_inquiry(state, value("inquiry-question"), title)
    if ctx.get("inquiry_form") is state:
        ctx.update(inquiry_receipt=receipt, inquiry_incoming=False, inquiry_offset=0)
        await go(own_inquiries_path(0, receipt) if title else "inquiries")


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
            row["inquiry_id"] == key and row["answer"] is not None
            for row in (visible_inquiry_rows() or ())
        ):
            raise
        ctx.update(message="すでに回答済みです。先に確定した回答を表示しました。", error=True)
    else:
        await load()


async def load_inquiries(_page: str) -> None:
    """表示中の問い合わせ一覧を取得する。"""
    args = route_params()
    scope = args.get("scope")
    view = inquiry_view_key()
    ticket = object()
    ctx["inquiry_load_ticket"] = ticket
    ctx.pop("inquiry_view", None)
    if view is None:
        raise client.InputError("問い合わせの表示対象を確認できませんでした")
    incoming = view[2] and (
        scope == "incoming" or (scope != "mine" and ctx.get("inquiry_incoming", True))
    )
    offset = ctx.get("inquiry_offset", 0)
    if scope == "mine" or (
        incoming and scope == "incoming" and fullmatch(r"[0-9a-f]{32}", args.get("selected", ""))
    ):
        raw = args.get("offset") or ""
        offset = int(raw) if raw.isascii() and raw.isdecimal() and len(raw) <= 8 else 0
        offset -= offset % 20
    ctx.update(inquiry_incoming=incoming, inquiry_offset=offset)
    params = {"incoming": str(incoming).lower(), "offset": offset, "numbered": "true"}
    try:
        rows = await messages_api.inquiries(params)
    except client.ResponseError:
        if ctx.get("inquiry_load_ticket") is not ticket or inquiry_view_key() != view:
            return
        raise
    if ctx.get("inquiry_load_ticket") is ticket and inquiry_view_key() == view:
        ctx.update(inquiries=rows, inquiry_view=view)


async def change_scope() -> None:
    """表示対象を切り替え、先頭の問い合わせから取得する。"""
    ctx["inquiry_offset"] = 0
    await go("inquiries?scope=" + ("incoming" if value("inquiry-scope") == "incoming" else "mine"))
