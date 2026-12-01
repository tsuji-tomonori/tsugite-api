"""商品詳細と公開状態を管理する。"""

from __future__ import annotations

import asyncio
from typing import Any

from apis import access as access_api
from apis import client
from apis import organization as organization_api
from apis import products as products_api
from js import window
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, value


async def publication(asset: dict[str, Any]) -> None:
    """商品の公開状態を切り替える。"""
    await products_api.publication(
        asset["id"], not (asset["published"] or asset.get("publication_stage"))
    )
    await load()
    ctx["message"] = "掲載状態を更新しました"


async def review_publication(
    asset: dict[str, Any], approved: bool, field_id: str = "publication-reason", node: int | None = None
) -> None:
    """現在の公開承認段階に判断を記録する。"""
    reason = value(field_id)
    if not reason:
        raise client.FieldError({field_id: "公開判断の理由を入力してください。"})
    if not approved and not window.confirm("公開申請を却下しますか？"):
        ctx["keep_form"] = True
        return
    if node is None and asset.get("reviewable"):
        node = int(value("publication-node-" + asset["id"]))
    await products_api.decide_publication(
        asset["id"],
        {
            **({"node": node} if node is not None else {}),
            "revision": asset["revision"],
            "approved": approved,
            "reason": reason,
        },
    )
    if field_id == "publication-reason":
        await go("inbox")
    else:
        await load()
    ctx["message"] = "公開申請の判断を記録しました"


async def load_listing(page: str) -> None:
    """詳細・権限・利用申請を読み込む。"""
    ctx["detail"] = None
    ctx["detail"] = await products_api.asset(page.split("/", 1)[1])
    ctx["keys"] = await access_api.keys()
    if ctx["detail"]["owner"] in ctx["me"]["owners"]:
        ctx["op_policy"] = await products_api.operations(ctx["detail"]["id"])
        ctx["policy"], ctx["policy_directory"] = await asyncio.gather(
            products_api.policy(ctx["detail"]["id"]), organization_api.workspace()
        )
    if page.startswith("edit/"):
        ctx["publication_policy"] = await products_api.publication_policy()
    ctx["rights"] = await access_api.asset_requests(ctx["detail"]["id"])
