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
from runtime.portal_ui import ctx, route, value, viewer

from actions.decision_confirmation import confirmed_approval, confirmed_reason


async def approve_access_stage(row: dict[str, Any], field_id: str, node: int | None = None) -> None:
    """受信一覧で選択した利用審査を、確定前の確認を経て承認する。"""
    await confirm_access_stage(row, field_id, node)


async def confirm_access_stage(row: dict[str, Any], field_id: str, node: int | None) -> bool:
    """現在の版への承認を送信し、同じ受付が最終承認されたかを返す。"""
    reason = value(field_id)
    if not reason:
        raise client.FieldError({field_id: "理由を入力してください。"})
    if node is None and row.get("reviewable"):
        node = int(value("node-" + row["id"]))
    title = row.get("name") or row.get("asset_name") or row["id"]
    if not confirmed_approval("利用承認依頼", title, node, reason):
        return False
    saved = await _record_decision(row, "approve", reason, node)
    return saved is not None and (saved.get("id"), saved.get("revision"), saved.get("status")) == (
        row["id"],
        row["revision"] + 1,
        "approved",
    )


WITHDRAW_EFFECT = "この申請の審査を終了します。必要なときは再申請できます。"


def withdrawal_target(row: dict[str, Any]) -> str:
    """選んだ申請の商品・所属先・環境と、個人か共有かを示す。"""
    environment = str(row.get("environment", ""))
    scope = "個人申請" if row.get("subject") else "プロジェクト申請"
    return " · ".join(
        str(part)
        for part in (
            row.get("asset_name") or row.get("asset_id"),
            row.get("project"),
            LABEL.get(environment, environment),
            scope,
        )
        if part
    )


async def withdraw_from_dialog(row: dict[str, Any], field_id: str) -> None:
    """現在の本人の申請だけを、画面内で確定した理由で取り下げる。"""
    applicant = viewer()
    if (
        not applicant
        or route() != "mine"
        or row["status"] != "pending"
        or (row.get("applicant") or row.get("subject")) != applicant
        or not any(current is row for current in ctx.get("rows", ()))
    ):
        raise client.FieldError({field_id: "現在の申請を開き直してください。"})
    reason = value(field_id)
    if not reason:
        raise client.FieldError({field_id: "理由を入力してください。"})
    await _record_decision(row, "withdraw", reason)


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
        "withdraw": WITHDRAW_EFFECT,
    }
    if decision == "withdraw":
        target = withdrawal_target(row)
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
    await _record_decision(row, decision, reason, node)


async def _record_decision(
    row: dict[str, Any], decision: str, reason: str, node: int | None = None
) -> dict[str, Any] | None:
    """確定した判断を申請の版とともに送信し、競合時は最新を読み直す。"""
    if node is None and row.get("reviewable"):
        node = int(value("node-" + row["id"]))
    try:
        saved = await access_api.review(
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
        return None
    await load()
    ctx["message"] = "申請状態を更新しました"
    return saved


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
