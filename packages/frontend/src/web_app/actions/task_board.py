"""通知から開くタスクの状態を取得し、現在の担当段階を処理する。"""

import asyncio

from apis import access, messages, products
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
        messages.inquiry_board(incoming, offsets.get("open", 0), offsets.get("answered", 0)),
        messages.task_reviews(offsets.get("review", 0)),
    )
    ctx["board"] = {
        "offsets": offsets,
        "grants": [row for row in grants if row["status"] == "pending"],
        "publications": publications,
        "unanswered": inquiries["unanswered"],
        "answered": inquiries["answered"],
        "reviews": reviews,
    }


async def board_page(source: str, offset: int) -> None:
    """選んだ履歴のページを切り替える。"""
    await fetch_board({**ctx["board"]["offsets"], source: offset})
