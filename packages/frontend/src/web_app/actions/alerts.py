"""利用件数ルールを管理する。"""

from __future__ import annotations

from apis import activity as activity_api
from apis.client import FieldError
from routing.portal_navigation import go
from runtime.portal_ui import ctx, value


async def save_alert() -> None:
    """入力した利用件数ルールを保存する。"""
    asset, project, env = value("alert-target").split("/")
    field = "alert-threshold"
    invalid = {field: "しきい値は1から100000000までの整数で入力してください。"}
    try:
        threshold = int(value(field))
    except ValueError:
        raise FieldError(invalid) from None
    if not 1 <= threshold <= 100_000_000:
        raise FieldError(invalid)
    await activity_api.save_alert(
        {
            "asset_id": asset,
            "project": project,
            "environment": env,
            "threshold": threshold,
            "minutes": int(value("alert-minutes")),
            "stop": value("alert-action") == "stop",
            "enabled": value("alert-action") != "off",
        }
    )
    await go("alerts")
    ctx["message"] = "アラート設定を保存しました"
