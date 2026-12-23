"""提供元への明示共有・割当・回答の読取と操作を扱う。"""

from re import fullmatch
from typing import Any
from urllib.parse import urlencode

from apis import client, products
from js import document, window
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, route_params, value

BASE = "/provider-inquiries"
SCOPES = {"mine": "自分の問い合わせ", "assigned": "自分の担当のみ", "triage": "担当を設定"}


def view_identity() -> tuple[str, str, tuple[str, ...], bool]:
    """戻りの応答を認証の変わった画面で再利用しない。"""
    account = ctx.get("me") or {}
    return (
        str(window.location.hash),
        account.get("subject", ""),
        tuple(sorted(account.get("owners", ()))),
        bool(account.get("admin")),
    )


def destination(scope: str, offset: int = 0, selected: str = "") -> str:
    """一覧の役割と選択受付を同じリンクに保つ。"""
    query: dict[str, str | int] = dict(scope=scope, offset=offset)
    if selected:
        query["selected"] = selected
    return "provider-inquiries?" + urlencode(query)


def safe_key(value: str) -> bool:
    """同じ形式に限定して受付や商品を開く。"""
    return fullmatch(r"[0-9a-f]{32}", value) is not None


async def load_provider_inquiries(_page: str) -> None:
    """現在の権限で作成した一覧に実在する受付だけを開く。"""
    ticket = object()
    identity = view_identity()
    ctx.update(provider_inquiry_read=ticket, provider_inquiry_snapshot=None)
    args = route_params()
    scope = args.get("scope", "mine")
    if scope not in SCOPES or (scope == "triage" and not identity[3]):
        scope = "mine"
    raw_offset = args.get("offset", "0")
    offset = (
        int(raw_offset)
        if raw_offset.isascii() and raw_offset.isdecimal() and len(raw_offset) <= 7
        else 0
    )
    rows = await client.request_rows(BASE + "?" + urlencode({"scope": scope, "offset": offset}))
    key = args.get("selected", "")
    selected = next((r for r in rows[:20] if r["inquiry_id"] == key), None) if safe_key(key) else None
    record, candidates = None, []
    if selected:
        path = BASE + "/" + key
        try:
            if scope == "triage":
                candidates = await client.request_rows(path + "/assignment")
            else:
                record = await client.request_object(path)
        except client.ResponseError as error:
            if error.status != 404:
                raise
    if ctx.get("provider_inquiry_read") is ticket and view_identity() == identity:
        ctx["provider_inquiry_snapshot"] = dict(
            identity=identity,
            scope=scope,
            offset=offset,
            rows=rows,
            selected=selected,
            record=record,
            candidates=candidates,
        )


async def load_provider_inquiry_form(page: str) -> None:
    """対象商品名と提供元は公開APIから再取得する。"""
    key = page.partition("?")[0].removeprefix("provider-inquiries/create/")
    identity = view_identity()
    ctx["provider_inquiry_form"] = None
    if not safe_key(key):
        return
    asset = await products.asset(key)
    if view_identity() == identity and asset["id"] == key and asset["published"]:
        ctx["provider_inquiry_form"] = {"asset": asset, "identity": identity}


async def send_provider_inquiry() -> None:
    """利用者の共有同意と同じ送信内容だけを再送できるようにする。"""
    form: dict[str, Any] | None = ctx.get("provider_inquiry_form")
    element = document.getElementById("provider-inquiry-consent")
    if form is None or form["identity"] != view_identity() or element is None or not element.checked:
        raise client.InputError("この提供元への共有を確認してください。")
    title = value("provider-inquiry-title")
    question = value("provider-inquiry-question")
    if not 1 <= len(title) <= 120 or not 2 <= len(question) <= 2000:
        raise client.InputError("件名は1〜120文字、本文は2〜2000文字で入力してください。")
    key = form["asset"]["id"]
    pending = (key, title, question)
    if form.get("draft") != pending:
        form.update(draft=pending, inquiry_id=str(window.crypto.randomUUID()))
    submitted_id = form["inquiry_id"]
    saved = await client.request_object(
        BASE,
        "POST",
        dict(
            inquiry_id=submitted_id,
            asset_id=key,
            title=title,
            question=question,
            share_with_provider=True,
        ),
    )
    if form["identity"] == view_identity() and ctx.get("provider_inquiry_form") is form:
        receipt = saved.get("inquiry_id")
        if not isinstance(receipt, str) or receipt != submitted_id.replace("-", ""):
            raise client.ResponseError("同じ受付番号を確認できませんでした。")
        await go(destination("mine", selected=receipt))


def current_snapshot() -> dict[str, Any] | None:
    """アカウントとURLが一致する結果だけを使う。"""
    data: dict[str, Any] | None = ctx.get("provider_inquiry_snapshot")
    return data if data and data["identity"] == view_identity() else None


async def update_inquiry(kind: str, key: str, revision: int) -> None:
    """画面で実際に選択中の受付と版を確定操作に使用する。"""
    snapshot = current_snapshot()
    selected = snapshot.get("selected") if snapshot else None
    if not snapshot or not selected or selected["inquiry_id"] != key or selected["revision"] != revision:
        raise client.InputError("対象が更新されました。読み直してください。")
    if kind == "assignment" and snapshot["scope"] == "triage":
        person = value("provider-inquiry-assignee")
        if person != "#clear" and not any(row["subject"] == person for row in snapshot["candidates"]):
            raise client.InputError("現在の担当候補か、明示的な割当解除を選んでください。")
        await client.api(
            BASE + "/" + key + "/assignment",
            "PUT",
            {"revision": revision, "assignee": None if person == "#clear" else person},
        )
    elif kind == "reply" and snapshot["scope"] == "assigned" and snapshot["record"]:
        answer = value("provider-inquiry-answer")
        if len(answer) < 2:
            raise client.InputError("回答を入力してください。")
        await client.api(BASE + "/" + key + "/reply", "PUT", {"revision": revision, "answer": answer})
    elif kind == "confirmation" and snapshot["scope"] == "mine" and snapshot["record"]:
        await client.api(BASE + "/" + key + "/confirmation?" + urlencode({"revision": revision}), "PUT")
    else:
        raise client.InputError("許可された受付操作を選んでください。")
    if current_snapshot() is snapshot:
        await load()
