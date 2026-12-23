"""通知の配信と既読状態を扱う。"""

from __future__ import annotations

from apis import messages as messages_api
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, value, viewer

GLOBAL_AUDIENCE = "全利用者（所属プロジェクトを問わない）"


async def send_notice() -> None:
    """選択した対象に通知を送る。"""
    sender = viewer()
    me = ctx["me"]
    if me["admin"]:
        project, asset = value("notify-project"), ""
        project_label = (
            GLOBAL_AUDIENCE
            if project == "*"
            else me.get("known_project_labels", {}).get(project, project)
        )
        asset_label = ""
    else:
        selection = value("notify-target")
        asset, project, _ = selection.split("/")
        target: dict[str, str] = next(
            (row for row in ctx.get("targets", ()) if row["id"] == selection), {}
        )
        project_label = target.get("project_label", project)
        asset_label = target.get("name", asset)
    receipt = await messages_api.notice(
        {
            "title": value("notify-title"),
            "body": value("notify-body"),
            "asset_id": asset,
            "project": project,
        }
    )
    await go("notifications")
    if sender and viewer() == sender:
        ctx["notice_receipt"] = (sender, receipt["id"], project_label, asset_label)
        ctx["message"] = "通知を送信しました"


async def read_notice(key: str) -> None:
    """通知を既読にする。"""
    await messages_api.read(key)
    await load()


async def more_notices(offset: int) -> None:
    """次の通知を表示する。"""
    ctx["notice_offset"] = offset
    await load()
