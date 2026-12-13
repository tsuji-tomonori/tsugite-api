"""商品詳細と公開状態を管理する。"""

from __future__ import annotations

import asyncio
from typing import Any

from apis import access as access_api
from apis import client
from apis import organization as organization_api
from apis import products as products_api
from js import window
from routing.portal_navigation import go, load, set_catalog_location
from runtime.portal_ui import ctx, route, value

from actions.catalog import catalog_parameters
from actions.decision_confirmation import confirmed_reason


async def publication(asset: dict[str, Any]) -> None:
    """商品の公開状態を切り替える。"""
    if asset["published"] or asset.get("publication_stage"):
        effect = (
            "新しい利用申請の受付を止めます。既存の利用権は継続します。再公開には公開申請が必要です。"
            if asset["published"]
            else "現在の公開審査を終了し、下書きに戻します。再度申請できます。"
        )
        if not window.confirm(
            f"{asset.get('name') or asset['id']}の掲載手続きを取り下げますか？\n{effect}"
        ):
            ctx["keep_form"] = True
            return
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
    if not approved:
        confirmed = confirmed_reason(
            f"{asset.get('name') or asset['id']}の公開申請を却下しますか？\n"
            "公開されず、提供者が修正して再申請できます。",
            reason,
            field_id,
        )
        if confirmed is None:
            return
        reason = confirmed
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
    ctx.pop("catalog_detail_rows", None)
    asset = await products_api.asset(page.split("/", 1)[1])
    ctx["keys"] = await access_api.keys()
    if asset["owner"] in ctx["me"]["owners"]:
        ctx["op_policy"] = await products_api.operations(asset["id"])
        ctx["policy"], ctx["policy_directory"] = await asyncio.gather(
            products_api.policy(asset["id"]), organization_api.workspace()
        )
    if page.startswith("edit/"):
        ctx["publication_policy"] = await products_api.publication_policy()
    ctx["rights"] = await access_api.asset_requests(asset["id"])
    ctx["detail"] = asset
    if page.startswith("api/") and (origin := ctx.get("catalog_detail_origin")):
        await load_catalog_detail_rows(page, origin)


async def load_catalog_detail_rows(page: str, origin: str) -> None:
    """詳細の横に置く検索結果も現在の閲覧権限で取得し直す。"""
    subject = ctx["me"]["subject"]
    state: dict[str, Any] = {}
    set_catalog_location(state, origin)
    try:
        result = await products_api.catalog(catalog_parameters("catalog", state))
    except client.ResponseError as error:
        if error.status == 401:
            raise
        return
    if route() != page or subject != (ctx.get("me") or {}).get("subject"):
        return
    if result["page"] != state["page"] or not any(
        row["id"] == page.split("/", 1)[1] for row in result["items"]
    ):
        return
    ctx["catalog_detail_rows"] = [{"id": row["id"], "name": row["name"]} for row in result["items"]]
