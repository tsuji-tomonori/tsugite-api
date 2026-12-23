"""リクエストIDで業務操作履歴に遷移する。"""

from __future__ import annotations

from actions.logs import audit_return_selection, remember_audit_return
from runtime.portal_ui import ctx

from routing.portal_navigation import go


async def trace_lookup(trace: str) -> None:
    """指定したリクエストIDを検索条件として履歴を開く。"""
    remember_audit_return(trace)
    ctx.update(audit_id=trace, audit_action="", audit_offset=0)
    await go("audit")


async def return_to_access_log() -> None:
    """現在の照合と同じ実行IDでアクセスログを開く。"""
    if (entry := audit_return_selection()) is not None:
        ctx.pop("audit_return", None)
        ctx["pending_audit_return"] = entry
        try:
            await go("audit-logs")
        finally:
            if ctx.get("pending_audit_return") is entry:
                ctx.pop("pending_audit_return", None)
