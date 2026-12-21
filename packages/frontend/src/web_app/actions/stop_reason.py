"""確定前の理由を検証し、許可済みの対象の理由だけを画面に渡す。"""

from apis import activity as activity_api
from apis import client
from runtime.portal_ui import ctx, route, value, viewer


def entered_stop_reason() -> str:
    """停止理由が入力されていることを確定前に確認する。"""
    reason = value("stop-reason")
    if not reason or len(reason) > 500:
        raise client.FieldError({"stop-reason": "停止理由を1〜500文字で入力してください。"})
    return reason


def selection(kind: str, key: str, request_id: str) -> tuple[object, ...]:
    """画面・利用者・対象の読み取りを、別の表示と混ぜないよう区別する。"""
    me = ctx.get("me") or {}
    return (
        route(),
        viewer(),
        bool(me.get("admin")),
        bool(me.get("auditor")),
        tuple(me.get("leads", ())),
        kind,
        key,
        request_id,
    )


async def read_stop_reason(kind: str, key: str, request_id: str) -> None:
    """既存の監査明細と別の経路から、選んだ停止の理由だけを取得する。"""
    selected = selection(kind, key, request_id)
    ctx.pop("stop_reason_result", None)
    result = await activity_api.stop_reason(kind, key, request_id)
    if selection(kind, key, request_id) == selected:
        ctx["stop_reason_result"] = (selected, result["stop_reason"])
