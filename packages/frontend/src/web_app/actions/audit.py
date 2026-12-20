"""業務操作履歴の検索と出力を扱う。"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from apis import activity as activity_api
from js import window
from routing.portal_navigation import load
from runtime.portal_download import DownloadNotice, audit_reader, save_blob
from runtime.portal_ui import ctx, value


async def audit_filter() -> None:
    """入力した検索条件で履歴を更新する。"""
    ctx.pop("audit_download_notice", None)
    ctx.update(audit_id=value("audit-id"), audit_action=value("audit-action"), audit_offset=0)
    await load()


async def audit_page(offset: int) -> None:
    """指定位置から履歴を表示する。"""
    ctx["audit_offset"] = offset
    await load()


def audit_export_selection() -> tuple[object, ...]:
    """業務操作履歴の適用条件を取得する。"""
    return (audit_reader(ctx.get("me") or {}), ctx["audit_id"], ctx["audit_action"])


async def download_audit() -> None:
    """検索条件に合う全件をダウンロードする。"""
    ctx.pop("audit_download_notice", None)
    selection = audit_export_selection()
    parts = window.Array.new()
    params = {
        "action": ctx["audit_action"],
        "request_id": ctx["audit_id"],
        "limit": 250,
        "until": datetime.now(UTC).isoformat(),
    }
    offset = 0
    count = 0
    while True:
        rows = await activity_api.audit({**params, "offset": offset})
        parts.push("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
        count += len(rows)
        if len(rows) < 250:
            break
        offset += len(rows)
    filename = "audit-log.jsonl"
    save_blob(window.Blob.new(parts), filename)
    ctx["audit_download_notice"] = DownloadNotice(selection, filename, count)
