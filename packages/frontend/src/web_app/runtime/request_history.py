"""利用者ごとに呼び出しの再開先と固定した商品を保存する。"""

import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode
from uuid import uuid4

from apis import client
from js import window

from runtime.portal_ui import ctx


def storage_key(kind: str) -> str:
    """同じ端末を使う別の利用者と履歴を分ける。"""
    return "tsugite:" + str(ctx["me"]["subject"]) + ":" + kind


def records(kind: str) -> list[dict[str, Any]]:
    """保存できない端末でも画面を開けるようにする。"""
    try:
        data = json.loads(window.localStorage.getItem(storage_key(kind)) or "[]")
        return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []
    except Exception as exc:
        client.report(exc, "history.read")
        return []


def save(kind: str, rows: list[dict[str, Any]]) -> None:
    """保存容量や端末設定にかかわらず呼び出し結果を保つ。"""
    try:
        window.localStorage.setItem(storage_key(kind), json.dumps(rows, ensure_ascii=False))
    except Exception as exc:
        client.report(exc, "history.save")


def remember(entry: dict[str, Any], subject: str | None) -> None:
    """送信済みの操作だけを直近順に記録する。"""
    if subject and subject == (ctx.get("me") or {}).get("subject"):
        save(
            "calls",
            [{"id": str(uuid4()), "at": datetime.now(UTC).isoformat(), **entry}, *records("calls")][:30],
        )


async def toggle_pin(asset_id: str) -> None:
    """この端末で使う商品の固定を切り替える。"""
    pins = records("pins")
    kept = [r for r in pins if r.get("asset") != asset_id]
    save("pins", kept if len(kept) != len(pins) else [{"asset": asset_id}, *kept])


def console_url(asset: str, operation: str, env: str, project: str) -> str:
    """商品、操作、環境、プロジェクトを引き継ぐリンクを組み立てる。"""
    return "console/" + asset + "?" + urlencode({"operation": operation, "env": env, "project": project})
