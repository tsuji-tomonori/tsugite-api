"""利用申請の確認と審査を扱う。"""

from __future__ import annotations

from typing import Any

from apis import access as access_api
from apis import client, organization, products
from components.product_views import selected_step
from components.review_flow import read_flow
from content.portal_labels import LABEL, REQUEST_ACTIONS
from js import document
from routing.portal_navigation import load
from runtime.portal_ui import ctx, value

from actions.decision_confirmation import confirmed_approval, confirmed_reason


async def approve_access_stage(row: dict[str, Any], field_id: str, node: int | None = None) -> None:
    """選択された利用審査だけを、確定前の確認を経て承認する。"""
    reason = value(field_id)
    if not reason:
        raise client.FieldError({field_id: "理由を入力してください。"})
    if node is None and row.get("reviewable"):
        node = int(value("node-" + row["id"]))
    title = row.get("name") or row.get("asset_name") or row["id"]
    if confirmed_approval("利用承認依頼", title, node, reason):
        await decide(row, "approve", field_id, node)


async def decide(
    row: dict[str, Any], decision: str, field_id: str = "", node: int | None = None
) -> None:
    """選択した申請に判断結果を記録する。"""
    field_id = field_id or "reason-" + row["id"]
    reason = value(field_id)
    if not reason:
        raise client.FieldError({field_id: "理由を入力してください。"})
    verb = REQUEST_ACTIONS[decision].confirm
    effects = {
        "reject": "この申請では呼び出せません。申請者は内容を修正して再申請できます。",
        "revoke": "この利用権での呼び出しを停止します。再利用には新しい申請と承認が必要です。",
        "withdraw": "この申請の審査を終了します。必要なときは再申請できます。",
    }
    if decision == "withdraw":
        environment = str(row.get("environment", ""))
        scope = "個人申請" if row.get("subject") else "プロジェクト申請"
        target = " · ".join(
            str(part)
            for part in (
                row.get("asset_name") or row.get("asset_id"),
                row.get("project"),
                LABEL.get(environment, environment),
                scope,
            )
            if part
        )
    elif decision == "revoke" and "holder_name" in row:
        environment = str(row["environment"])
        scope = f"個人：{row['holder_name']}" if row["subject"] else "プロジェクト全体"
        target = " · ".join(
            (row["asset_name"], row["project_name"], LABEL.get(environment, environment), scope)
        )
    else:
        target = " · ".join(
            str(row[k]) for k in ("asset_name", "project", "environment") if row.get(k)
        ) or row.get("asset_id", "")
    if verb:
        confirmed = confirmed_reason(f"{target}　{verb}か？\n{effects[decision]}", reason, field_id)
        if confirmed is None:
            return
        reason = confirmed
    if node is None and row.get("reviewable"):
        node = int(value("node-" + row["id"]))
    try:
        await access_api.review(
            row["id"],
            {
                **({"node": node} if node is not None else {}),
                "action": decision,
                "revision": row["revision"],
                "reason": reason,
            },
        )
    except client.ResponseError as exc:
        if decision != "withdraw" or exc.status != 409:
            raise
        await load()
        ctx.update(message="別の操作が先に確定したため、申請状況を更新しました。", error=True)
        return
    await load()
    ctx["message"] = "申請状態を更新しました"


async def load_requests(page: str) -> None:
    """提出済みまたは受信した申請を取得する。"""
    ctx["rows"] = await access_api.request_list(page == "inbox")
    if page == "inbox":
        ctx["publication_requests"] = await products.publication_requests()
        if ctx["me"].get("admin"):
            ctx["policy_directory"] = await organization.workspace()
            ctx["publication_policy"] = await products.publication_policy()


async def save_guidelines() -> None:
    """管理者が入力した承認段階を順に保存する。"""
    rows = document.getElementById("publication-steps").querySelectorAll("select")
    await products.save_publication_policy(
        {
            "revision": ctx["publication_policy"]["revision"],
            "guidelines": value("publication-guidelines"),
            **(
                {"flow": read_flow("publication")}
                if value("publication-mode") == "flow"
                else {"steps": [selected_step(rows.item(i)) for i in range(rows.length)]}
            ),
        }
    )
    await load()
    ctx["message"] = "提供ガイドラインと公開承認の順番を保存しました"
