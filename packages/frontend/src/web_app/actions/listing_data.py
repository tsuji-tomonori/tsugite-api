"""商品詳細と公開状態を管理する。"""

from __future__ import annotations

import asyncio
from typing import Any

from apis import access as access_api
from apis import client
from apis import organization as organization_api
from apis import products as products_api
from content.product_pages import product_pages
from js import window
from routing.portal_navigation import go, load, set_catalog_location
from runtime.portal_ui import ctx, expire_session, render, route, route_params, value, viewer

from actions.catalog import catalog_parameters
from actions.decision_confirmation import confirmed_reason
from actions.publication_receipt import first_publication, publication_message, queue_publication_notice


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
    receipt = first_publication(asset, approved, field_id)
    decide = products_api.decide_publication_for_receipt if receipt else products_api.decide_publication
    try:
        result = await decide(
            asset["id"],
            {
                **({"node": node} if node is not None else {}),
                "revision": asset["revision"],
                "approved": approved,
                "reason": reason,
            },
        )
    except client.ResponseError as exc:
        if exc.status == 502 and approved and "active_board_offsets" in ctx:
            ctx["board"]["failed_check"] = (asset["id"], asset["revision"], str(exc))
        raise
    message = await publication_message(receipt, result, reason) if receipt and result else ""
    if field_id == "publication-reason":
        await go("inbox")
    else:
        await load()
    ctx["message"] = "公開申請の判断を記録しました"
    if receipt:
        queue_publication_notice(receipt, message)


async def load_listing(page: str) -> None:
    """詳細ページの表示対象を選んでから、そのページで使う情報だけを取得する。"""
    generation = ctx.get("navigation_read_generation")
    me = ctx["me"]
    ctx["detail"] = None
    ctx.pop("catalog_detail_rows", None)
    ctx.pop("catalog_detail_panel", None)
    requested = route_params().get("view", "")
    asset = await products_api.asset(page.split("/", 1)[1])
    data: dict[str, Any] = {}
    if page.startswith("edit/"):
        data["policy_directory"], data["publication_policy"] = await asyncio.gather(
            organization_api.workspace(), products_api.publication_policy()
        )
    else:
        section, _ = product_pages(asset, me, requested)
        if section == "operations":
            data["keys"], data["rights"] = await asyncio.gather(
                access_api.keys(), access_api.asset_requests(asset["id"])
            )
            if asset["owner"] in me["owners"] and not asset["published"]:
                data["policy_directory"] = await organization_api.workspace()
                if not asset.get("publication_stage"):
                    asset["draft_publication_policy"] = await products_api.publication_policy()
        elif section == "conditions":
            data["rights"] = await access_api.asset_requests(asset["id"])
        elif section == "visibility":
            data["policy"], data["policy_directory"] = await asyncio.gather(
                products_api.policy(asset["id"]), organization_api.workspace()
            )
        elif section == "permissions":
            data["op_policy"] = await products_api.operations(asset["id"])
    if generation is not ctx.get("navigation_read_generation") or ctx.get("me") is not me:
        return
    ctx.update(data, detail=asset)
    if page.startswith("api/") and (origin := ctx.get("catalog_detail_origin")):
        asyncio.create_task(load_catalog_detail_rows(page, origin, asset))


async def load_catalog_detail_rows(page: str, origin: str, asset: dict[str, Any]) -> None:
    """詳細を先に使えるようにし、現在の詳細だけに最新の検索結果を表示する。"""
    subject, access = viewer(), client.store.getItem("access")
    if not subject or not access:
        return
    state: dict[str, Any] = {}
    set_catalog_location(state, origin)
    try:
        result = await products_api.catalog(catalog_parameters("catalog", state))
    except client.ResponseError as error:
        if error.status == 401:
            while ctx["busy"] and not client.store.getItem("access"):
                await ctx["action_done"].wait()
            if ctx["me"] and not client.store.getItem("access"):
                browser = getattr(window, "portalUX", None)
                expire_session(browser.capture() if browser else None)
                ctx.update(message=str(error), error=True)
                render()
        return
    if (
        route() != page
        or ctx.get("detail") is not asset
        or ctx.get("catalog_detail_origin") != origin
        or subject != viewer()
        or access != client.store.getItem("access")
    ):
        return
    if result["page"] != state["page"] or not any(row["id"] == asset["id"] for row in result["items"]):
        return
    ctx["catalog_detail_rows"] = [{"id": row["id"], "name": row["name"]} for row in result["items"]]
    if panel := ctx.get("catalog_detail_panel"):
        panel.redraw()
