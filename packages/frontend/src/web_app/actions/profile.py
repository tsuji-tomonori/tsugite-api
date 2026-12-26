"""利用者プロフィールの読み書きを扱う。"""

from __future__ import annotations

import asyncio
from typing import Any

from apis import client
from apis import organization as organization_api
from runtime.portal_ui import ctx, route, value


def remember_name(profile: dict[str, Any]) -> None:
    """本人の表示名だけをログイン中のヘッダー用に残す。"""
    subject = profile.get("subject")
    if subject and subject == (ctx.get("me") or {}).get("subject"):
        name = profile.get("display_name") or profile.get("full_name") or ""
        ctx["header_name"] = (subject, name)


async def load_header_name() -> None:
    """任意の表示名を読めない場合は所属で表示し、認証切れは通常どおり処理する。"""
    try:
        remember_name(await organization_api.profile("/me/profile"))
    except client.ResponseError as exc:
        if exc.status == 401:
            raise


def profile_endpoint(page: str) -> str:
    """表示対象に対応するAPIパスを選ぶ。"""
    if page == "profile":
        return "/me/profile"
    return "/members/" + page.partition("/")[2] + "/profile"


async def load_profile(page: str) -> None:
    """対象者のプロフィールを取得する。"""
    if page == "profile" or ctx["me"]["admin"]:
        profile, directory = await asyncio.gather(
            organization_api.profile(profile_endpoint(page)), organization_api.workspace()
        )
        if page == route():
            ctx.update(member_profile=profile, profile_directory=directory)
            if page == "profile":
                remember_name(profile)


async def save(endpoint: str, revision: int) -> None:
    """変更したプロフィールを保存する。"""
    full_name = value("profile-full-name")
    if not full_name:
        raise client.FieldError({"profile-full-name": "氏名を入力してください"})
    ctx["member_profile"] = await organization_api.update_profile(
        endpoint,
        {
            "revision": revision,
            "full_name": full_name,
            "display_name": value("profile-display-name") or None,
        },
    )
    if endpoint == "/me/profile":
        remember_name(ctx["member_profile"])
    ctx["message"] = "プロフィールを保存しました"
