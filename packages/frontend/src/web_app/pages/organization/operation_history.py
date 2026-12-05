"""業務操作履歴画面の部品とルートを定義する。"""

from __future__ import annotations

from apis import activity as activity_api
from components.audit import audit_download_button, audit_search, audit_view
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_audit(_page: str) -> None:
    """現在のページの操作履歴を取得する。"""
    ctx["rows"] = await activity_api.audit(
        {
            "request_id": ctx["audit_id"],
            "action": ctx["audit_action"],
            "offset": ctx["audit_offset"],
            "limit": 31,
            "numbered": "true",
        }
    )


SCREENS = (
    Screen(
        "audit",
        "業務操作履歴",
        audit_view,
        load_audit,
        group="組織・管理",
        order=90,
        examples={"audit-download": audit_download_button, "audit": lambda: audit_search("", "approve")},
        purpose="申請や承認などの業務操作を検索し、履歴を確認します。",
    ),
)
