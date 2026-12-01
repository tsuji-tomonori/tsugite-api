"""利用申請の確認と審査を扱う。"""

from __future__ import annotations

from typing import Any

from apis import access as access_api
from apis import client, organization, products
from components.product_views import selected_step
from components.review_flow import read_flow
from js import document, window
from routing.portal_navigation import load
from runtime.portal_ui import ctx, value


async def decide(
    row: dict[str, Any], decision: str, field_id: str = "", node: int | None = None
) -> None:
    """選択した申請に判断結果を記録する。"""
    field_id = field_id or "reason-" + row["id"]
    reason = value(field_id)
    if not reason:
        raise client.FieldError({field_id: "理由を入力してください。"})
    verb = {"reject": "却下します", "revoke": "利用権を取り消します", "withdraw": "取り下げます"}.get(
        decision
    )
    if verb and not window.confirm(f"{row.get('asset_name') or row.get('asset_id', '')}：{verb}か？"):
        ctx["keep_form"] = True
        return
    if node is None and row.get("reviewable"):
        node = int(value("node-" + row["id"]))
    await access_api.review(
        row["id"],
        {
            **({"node": node} if node is not None else {}),
            "action": decision,
            "revision": row["revision"],
            "reason": reason,
        },
    )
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
