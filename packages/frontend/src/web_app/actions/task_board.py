"""通知から開くタスクの状態を取得し、現在の担当段階を処理する。"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import quote, unquote

from apis import access, client, messages, products
from js import document, window
from routing.portal_navigation import load
from runtime.portal_ui import ctx, value


async def load_board(_page: str) -> None:
    """閲覧者に許可された申請と問い合わせを一緒に取得する。"""
    await fetch_board(ctx.get("active_board_offsets", {}))


def task_path(key: str, source: str = "") -> str:
    """審査中の申請だけ検索先を添えて詳細URLを作る。"""
    return "#/tasks/" + key + ("/" + quote(source, safe="/") if source else "")


async def review_material(board: dict[str, Any], source: str) -> None:
    """公開審査を開いたときだけ閲覧可能な商品仕様を取得する。"""
    if source.startswith("publication/"):
        try:
            board["review_asset"] = await products.asset(source.split("/", 1)[1])
        except client.ResponseError as exc:
            if exc.status not in (403, 404):
                raise


async def load_ticket(page: str) -> None:
    """直接開いたタスクを現在の閲覧権限で取得する。"""
    if "active_board_offsets" in ctx:
        await load_board("tasks")
        return
    key, _, source_path = page.removeprefix("tasks/").partition("/")
    source = unquote(source_path)
    board: dict[str, Any] = {"offsets": {}}
    ctx["board"] = board
    if not key:
        return
    try:
        row = await messages.shared_task(key, source)
    except client.ResponseError as exc:
        if exc.status != 404:
            raise
    else:
        board["remote_task"] = (key, row)
        board["share_path"] = task_path(key, source)
        await review_material(board, source)


async def copy_task(path: str, summary: str) -> None:
    """チャットへ貼り付けるタスクキー・件名・絶対URLをコピーする。"""
    key = path.removeprefix("#/tasks/").partition("/")[0]
    url = str(window.location.origin) + str(window.location.pathname) + path
    try:
        await window.navigator.clipboard.writeText(f"[{key}] {summary}\n{url}")
    except Exception as exc:
        raise client.InputError(
            "コピーできませんでした。タスクキーと件名、アドレス欄のURLを選択してコピーしてください。"
        ) from exc
    ctx["message"] = "✓ タスクキー・件名・リンクをコピーしました"


async def fetch_board(offsets: dict[str, int]) -> None:
    """同じ時点で要求した各列のページをまとめて表示に反映する。"""
    incoming = bool(ctx["me"]["admin"])
    grants, publications, inquiries, reviews = await asyncio.gather(
        access.request_list(True),
        products.publication_requests(),
        messages.inquiry_board(
            incoming,
            offsets.get("open", 0),
            offsets.get("answered", 0),
            offsets.get("history", 0),
            offsets.get("awaiting", 0),
            offsets.get("completed", 0),
            **({"actionable": True} if (ctx.get("board") or {}).get("scope") == "actionable" else {}),
        ),
        messages.task_reviews(offsets.get("review", 0)),
    )
    if "awaiting_count" in inquiries:
        last = max(0, inquiries["awaiting_count"] - 1) // 20 * 20
        if offsets.get("awaiting", 0) > last:
            await fetch_board({**offsets, "awaiting": last})
            return
    previous = ctx.get("board") or {}
    ctx["board"] = {
        "lane": previous.get("lane", "すべて"),
        "scope": previous.get("scope", "all"),
        "offsets": offsets,
        "grants": [row for row in grants if row["status"] == "pending"],
        "publications": publications,
        **inquiries,
        "reviews": reviews,
    }


async def board_page(source: str, offset: int) -> None:
    """選んだ履歴のページを切り替える。"""
    await fetch_board({**ctx["board"]["offsets"], source: offset})


async def process_card(
    board: dict[str, Any], operation: Callable[..., Awaitable[None]], *args: Any
) -> None:
    """他の担当者の確定や権限変更を受けたら、現在のページで操作できるカードを読み直す。"""
    if ctx.get("board") is not board:
        return
    ctx["active_board_offsets"] = board["offsets"]
    try:
        await operation(*args)
    except client.ResponseError as exc:
        if exc.status == 502 and args and isinstance(args[0], dict):
            board["failed_check"] = (args[0].get("id"), str(exc))
        if exc.status not in (403, 409):
            raise
        offsets = board["offsets"]
        ctx.pop("board", None)
        try:
            await fetch_board(offsets)
        except client.ResponseError:
            ctx.update(
                message=f"{exc}　最新のタスクを取得できません。再読み込みしてください。", error=True
            )
        else:
            ctx.update(message=f"{exc}　最新のタスクを表示しました。", error=True)
    finally:
        ctx.pop("active_board_offsets", None)
        updated = ctx.get("board")
        if updated is not None and updated is not board and "anchor" in board:
            updated.update(
                lane=board.get("lane", "すべて"),
                scope=board.get("scope", "all"),
                anchor=board["anchor"],
                list_hash=board.get("list_hash", "#/tasks"),
                share_path=board.get("share_path", "#/tasks"),
            )
            if ctx["message"]:
                updated["return_notice"] = (ctx["message"], ctx["error"])
            window.history.back()
        elif updated is not None and updated is not board and "remote_task" in board:
            origin = ctx.get("ticket_origin", "tasks")
            if origin == "inbox":
                window.history.replaceState(None, "", "#/inbox")
                await load()
            else:
                window.history.replaceState(None, "", "#/tasks")
                ctx["loaded_hash"] = "#/tasks"


async def choose_assignee(params: dict[str, Any], field_id: str) -> None:
    """担当者を選ぶ段階についてだけ候補を取得する。"""
    board = ctx["board"]
    rows = await messages.assignment_candidates(params)
    board.setdefault("candidates", {})[field_id] = rows


async def save_assignee(params: dict[str, Any], field_id: str) -> None:
    """担当変更後は同じページの版と担当を取り直す。"""
    await messages.assign_task({**params, "subject": value(field_id) or None})
    await fetch_board(ctx["board"]["offsets"])


async def confirm_answer(key: str) -> None:
    """回答確認後にボードの列を更新する。"""
    await messages.confirm_inquiry(key)
    await fetch_board(ctx["board"]["offsets"])


async def show_lane(lane: str) -> None:
    """取得済みの列を切り替え、各列のページ位置を保持する。"""
    ctx["board"]["lane"] = lane


async def change_review_scope() -> None:
    """閲覧中の審査を選択した宛先に絞る。"""
    previous = ctx["board"].get("scope", "all")
    scope = value("review-scope")
    ctx["board"]["scope"] = scope
    if "actionable" in (previous, scope):
        window.history.replaceState(
            None, "", "#/tasks?scope=actionable" if scope == "actionable" else "#/tasks"
        )
        await fetch_board({})


async def select_task(detail: Callable[..., None] | None = None, *args: Any) -> None:
    """表示中のページと絞り込みを維持して一覧と詳細を切り替える。"""
    board = ctx["board"]
    if detail is None:
        if "anchor" in board:
            ctx["keep_form"] = True
            window.history.back()
        else:
            board.pop("selected", None)
    else:
        board["selected"] = (detail, args)


def focus_ticket(key: str, top: float, scroll: float) -> None:
    """再描画後、カードを開いたときの画面内の位置とフォーカスに戻す。"""
    if button := document.getElementById("ticket-" + key):
        button.focus()
        window.scrollBy(0, button.getBoundingClientRect().top - top)
    else:
        window.scrollTo(0, scroll)


def restore_board_history() -> bool:
    """一覧と詳細間の履歴移動では、取得済みの同じページで選択を復元する。"""
    board = ctx.get("board")
    if not board or not (anchor := board.get("anchor")):
        return False
    key, top, scroll = anchor
    target = str(window.location.hash)
    path = board.get("share_path", "#/tasks")
    if target == path and window.history.state == "ticket-" + key and "last_detail" in board:
        board["selected"] = board["last_detail"]
        window.scrollTo(0, 0)
    elif (
        target == board.get("list_hash", "#/tasks")
        and ctx.get("loaded_hash") == path
        and not window.history.state
    ):
        board.pop("selected", None)
        if notice := board.pop("return_notice", None):
            ctx["message"], ctx["error"] = notice
        asyncio.get_running_loop().call_soon(focus_ticket, key, top, scroll)
    else:
        return False
    ctx["loaded_hash"] = target
    return True


async def open_ticket(
    key: str, path: str, summary: str, detail: Callable[..., None], *args: Any
) -> None:
    """元のカードの高さと履歴を記録して詳細へ進む。"""
    board = ctx["board"]
    anchor = board.get("anchor") if board.get("selected") else None
    if anchor and anchor[0] == key:
        return
    if anchor:
        _, top, scroll = anchor
    else:
        button = document.getElementById("ticket-" + key)
        top, scroll = button.getBoundingClientRect().top, window.scrollY
    material: dict[str, Any] = {}
    await review_material(material, unquote(path.removeprefix("#/tasks/").partition("/")[2]))
    board.pop("review_asset", None)
    board.update(material, anchor=(key, top, scroll))
    await select_task(detail, *args)
    board.update(last_detail=board["selected"], share_path=path, summary=summary)
    if anchor:
        window.history.replaceState("ticket-" + key, "", path)
    else:
        board["list_hash"] = str(window.location.hash)
        window.history.replaceState(None, "", window.location.hash)
        window.history.pushState("ticket-" + key, "", path)
    ctx["loaded_hash"] = path
    window.scrollTo(0, 0)
