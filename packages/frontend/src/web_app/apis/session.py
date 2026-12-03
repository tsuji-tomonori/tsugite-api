"""ポータルの起動とセッションのAPIを呼び出す。"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from apis import client


async def config() -> dict[str, Any]:
    """起動設定を取得する。"""
    return await client.request_object("/config")


@cache
def legacy_projection() -> dict[str, list[str]]:
    """配布時にCedarから生成した旧API用の画面一覧を読み込む。"""
    table: dict[str, list[str]] = json.loads(Path("screen_projection.json").read_text())
    return table


async def me() -> dict[str, Any]:
    """ログイン中の利用者を取得する。"""
    user = await client.request_object("/me")
    if "allowed_screens" not in user and (
        isinstance(user.get("subject"), str)
        and user["subject"]
        and all(isinstance(user.get(key), bool) for key in ("admin", "auditor", "can_view_interest"))
        and all(isinstance(user.get(key), list) for key in ("owners", "leads"))
    ):
        fields = ("admin", "owners", "leads", "auditor", "can_view_interest")
        key = "".join("1" if user[field] else "0" for field in fields)
        user = {**user, "allowed_screens": legacy_projection()[key]}
    return user


async def demo(persona: str) -> dict[str, Any]:
    """デモ利用者としてログインする。"""
    return await client.request_object("/demo/" + persona, "POST")
