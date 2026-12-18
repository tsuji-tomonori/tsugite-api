"""ユーザー管理の操作を扱う。"""

from __future__ import annotations

from typing import Any

from apis import client
from apis import organization as organization_api
from js import window
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, route, value


async def member_add() -> None:
    """フォームの利用者を招待する。"""
    username = value("member-email")
    if not username:
        raise client.InputError("ユーザー名（メールアドレス）を入力してください")
    full_name = value("member-full-name")
    if not full_name:
        raise client.InputError("氏名を入力してください")
    await organization_api.add_member(
        {
            "email": username,
            "full_name": full_name,
            "display_name": value("member-display-name") or None,
            "project": value("member-project"),
        }
    )
    await go("members")
    ctx["message"] = "ユーザーを追加しました"


async def member_remove(row: dict[str, Any]) -> None:
    """確認済みの利用者を削除する。"""
    if not window.confirm(
        row["username"]
        + " を削除してログインを停止しますか？\n"
        + "発行済みの個人トークンも使えなくなります。\n"
        + "同じメールアドレスを再登録しても既存の利用権は復元されません。"
    ):
        return
    await organization_api.remove_member(row["subject"])
    ctx.update(member_cursor="", member_cursors=[""])
    await go("members")


async def filter_members() -> None:
    """検索条件を変えるときは先頭のページに戻す。"""
    ctx.update(
        member_cursor="",
        member_cursors=[""],
        member_prefix=value("member-prefix"),
        member_admins=value("member-scope") == "admin",
    )
    await load()


async def member_page(cursor: str) -> None:
    """カーソルの位置に移動し、取得できた結果から読み直せるようにする。"""
    ctx["member_cursor"] = cursor
    await load()
    if route() == "members" and ctx.get("members") is not None:
        ctx["navigation_focus"] = "list-results"


async def change_admin_role(row: dict[str, Any]) -> None:
    """対象者と操作を確認して管理者権限を更新する。"""
    grant = not row.get("admin")
    action = "付与" if grant else "剥奪"
    if not window.confirm(
        f"{row['username']} の管理者権限を{action}しますか？\n管理操作の可否が変わります。管理者が再設定できます。"
    ):
        return
    await organization_api.set_admin_role(row["subject"], grant)
    if not grant and row["subject"] == ctx["me"]["subject"]:
        await go("catalog")
    else:
        await load()
    ctx["message"] = f"管理者権限を{action}しました"
