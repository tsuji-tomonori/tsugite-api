"""通知から開くタスクの状態を取得し、現在の担当段階を処理する。"""

import asyncio
from collections.abc import Awaitable, Callable
from copy import deepcopy
from typing import Any
from urllib.parse import quote, unquote

from apis import access, client, messages, products
from js import document, window
from routing.portal_navigation import load
from runtime.portal_ui import ctx, value, viewer

from actions.publication_receipt import show_publication_notice


async def load_board(_page: str) -> None:
    """閲覧者に許可された申請と問い合わせを一緒に取得する。"""
    await fetch_board(ctx.get("active_board_offsets", {}))


def board_location() -> str:
    """表示中のタスクが操作開始時と同じかを調べる。"""
    return str(getattr(getattr(window, "location", None), "hash", ""))


def review_viewer() -> dict[str, Any]:
    """一覧を取得した利用者の識別子と、審査・問い合わせの閲覧範囲を記録する。"""
    me = ctx.get("me") or {}
    keys = (
        "subject",
        "admin",
        "auditor",
        "allowed_screens",
        "projects",
        "owners",
        "leads",
        "departments",
        "titles",
        "metadata",
    )
    return deepcopy({key: me.get(key) for key in keys})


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
        view = ctx.get("active_board_view")
        if not view or (view[0], view[1]) == (board_location(), viewer()):
            if view:
                ctx["board"] = {"lane": view[2], "scope": view[3]}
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
    active = bool(ctx.get("active_board_view"))
    if active:
        generation, identity, location = (
            ctx.get("navigation_read_generation"),
            review_viewer(),
            board_location(),
        )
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
    provider_inquiries = []
    if (ctx.get("board") or {}).get("scope") == "actionable" and ctx["me"].get("owners"):
        provider_identity = (ctx.get("navigation_read_generation"), review_viewer(), board_location())
        try:
            provider_inquiries = await client.request_rows("/provider-inquiries?scope=assigned")
        except client.ResponseError as error:
            if error.status != 404:
                raise
        if provider_identity != (
            ctx.get("navigation_read_generation"),
            review_viewer(),
            board_location(),
        ):
            return
    if active and (
        ctx.get("navigation_read_generation") is not generation
        or review_viewer() != identity
        or board_location() != location
    ):
        return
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
        "provider_inquiries": provider_inquiries,
        **inquiries,
        "reviews": reviews,
    }


async def board_page(source: str, offset: int) -> None:
    """選んだ履歴のページを切り替える。"""
    await fetch_board({**ctx["board"]["offsets"], source: offset})


async def keep_approved_access(
    board: dict[str, Any],
    updated: dict[str, Any],
    origin: str,
    subject: str | None,
    detail: Callable[..., None],
) -> bool:
    """広い一覧内で選んだ利用審査に限り、本人の同じ最終判断を表示する。"""
    path = board.get("share_path")
    if (
        not subject
        or not board.get("selected")
        or not board.get("anchor")
        or origin != path
        or not window.matchMedia("(min-width: 1100px)").matches
    ):
        return False
    key, _, source = path.removeprefix("#/tasks/").partition("/")
    if not key.startswith("REV-") or not source.startswith("access/"):
        return False
    review_id = key.removeprefix("REV-")
    generation = ctx.get("navigation_read_generation")
    identity = review_viewer()
    row = next((item for item in updated["reviews"] if item.get("id") == review_id), None)
    if row is None:
        try:
            row = await messages.shared_task(key, "")
        except client.ResponseError:
            return False
    if (
        ctx.get("board") is not updated
        or ctx.get("navigation_read_generation") is not generation
        or review_viewer() != identity
        or viewer() != subject
        or board_location() != origin
        or row.get("id") != review_id
        or row.get("action") != "approve"
        or row.get("final") is not True
    ):
        return False
    selection = (detail, (row,))
    key = "review-" + review_id
    _, top, scroll = board["anchor"]
    updated.update(
        selected=selection,
        last_detail=selection,
        confirmed_selection=selection,
        confirmed_viewer=identity,
        anchor=(key, top, scroll),
        summary=row["name"],
    )
    window.history.replaceState("ticket-" + key, "", path)
    return True


async def process_card(
    board: dict[str, Any],
    operation: Callable[..., Awaitable[bool | None]],
    *args: Any,
    approved_detail: Callable[..., None] | None = None,
) -> None:
    """他の担当者の確定や権限変更を受けたら、現在のページで操作できるカードを読み直す。"""
    if ctx.get("board") is not board:
        return
    origin, subject = board_location(), viewer()
    ctx["active_board_offsets"] = board["offsets"]
    if approved_detail is not None:
        ctx["active_board_view"] = (
            origin,
            subject,
            board.get("lane", "すべて"),
            board.get("scope", "all"),
        )
    approved = recovered_conflict = False
    try:
        approved = await operation(*args) is True
    except client.ResponseError as exc:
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
            recovered_conflict = True
            ctx.update(message=f"{exc}　最新のタスクを表示しました。", error=True)
    finally:
        ctx.pop("active_board_offsets", None)
        ctx.pop("active_board_view", None)
        updated: dict[str, Any] | None = ctx.get("board")
        stays_here = origin == board_location() and viewer() == subject
        if updated is not None and updated is not board and "anchor" in board and stays_here:
            updated.update(
                lane=board.get("lane", "すべて"),
                scope=board.get("scope", "all"),
                anchor=board["anchor"],
                list_hash=board.get("list_hash", "#/tasks"),
                share_path=board.get("share_path", "#/tasks"),
            )
            if approved_detail is not None:
                updated["confirmed_viewer"] = review_viewer()
            kept = (
                approved
                and approved_detail is not None
                and await keep_approved_access(board, updated, origin, subject, approved_detail)
            )
            if kept:
                ctx["navigation_focus"] = "heading"
            elif ctx.get("board") is updated and origin == board_location() and viewer() == subject:
                if ctx["message"]:
                    current: dict[str, Any] = ctx["board"]
                    current["return_notice"] = (ctx["message"], ctx["error"])
                    if recovered_conflict:
                        current["recovered_conflict"] = True
                window.history.back()
        elif updated is not None and updated is not board and "remote_task" in board and stays_here:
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
    target = board_location()
    path = board.get("share_path", "#/tasks")
    returning = (
        target == board.get("list_hash", "#/tasks")
        and ctx.get("loaded_hash") == path
        and not window.history.state
    )
    if (saved := board.get("confirmed_viewer")) and saved != review_viewer():
        notice = board.pop("return_notice", None)
        recovered = board.pop("recovered_conflict", False)
        ctx.pop("board", None)
        if (
            recovered
            and returning
            and (subject := viewer())
            and saved.get("subject") == subject
            and notice
        ):
            ctx["message"], ctx["error"] = notice
        return False
    if target == path and window.history.state == "ticket-" + key and "last_detail" in board:
        board["selected"] = board["last_detail"]
        window.scrollTo(0, 0)
    elif returning:
        board.pop("selected", None)
        board.pop("recovered_conflict", None)
        if notice := board.pop("return_notice", None):
            ctx["message"], ctx["error"] = notice
        show_publication_notice(board)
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
        board["list_hash"] = board_location()
        window.history.replaceState(None, "", window.location.hash)
        window.history.pushState("ticket-" + key, "", path)
    ctx["loaded_hash"] = path
    window.scrollTo(0, 0)
