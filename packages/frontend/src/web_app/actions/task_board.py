"""通知から開くタスクの状態を取得し、現在の担当段階を処理する。"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from apis import access, client, messages, products
from runtime.portal_ui import ctx


async def load_board(_page: str) -> None:
    """閲覧者に許可された申請と問い合わせを一緒に取得する。"""
    await fetch_board({})


async def fetch_board(offsets: dict[str, int]) -> None:
    """同じ時点で要求した各列のページをまとめて表示に反映する。"""
    incoming = bool(ctx["me"]["admin"])
    grants, publications, inquiries, reviews = await asyncio.gather(
        access.request_list(True),
        products.publication_requests(),
        messages.inquiry_board(
            incoming, offsets.get("open", 0), offsets.get("answered", 0), offsets.get("history", 0)
        ),
        messages.task_reviews(offsets.get("review", 0)),
    )
    ctx["board"] = {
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
    try:
        await operation(*args)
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
            ctx.update(message=f"{exc}　最新のタスクを表示しました。", error=True)
