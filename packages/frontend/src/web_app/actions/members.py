"""ユーザー管理の操作を扱う。"""

from __future__ import annotations

from typing import Any

from apis import client
from apis import organization as organization_api
from js import window
from routing.portal_navigation import go, load
from routing.workspace_path import member_list_path
from runtime.portal_ui import ctx, route, value, viewer


async def member_add() -> None:
    """フォームの利用者を招待する。"""
    username = value("member-email")
    if not username:
        raise client.InputError("ユーザー名（メールアドレス）を入力してください")
    full_name = value("member-full-name")
    if not full_name:
        raise client.InputError("氏名を入力してください")
    project = value("member-project")
    if not project:
        raise client.InputError("登録先のプロジェクトを選んでください")
    await organization_api.add_member(
        {
            "email": username,
            "full_name": full_name,
            "display_name": value("member-display-name") or None,
            "project": project,
        }
    )
    await go("members")
    ctx["message"] = "ユーザーを追加しました"


async def member_remove(row: dict[str, Any]) -> None:
    """確認済みの利用者を削除する。"""
    origin, actor = route(), viewer()
    await organization_api.remove_member(row["subject"])
    if route() != origin or viewer() != actor:
        return
    ctx.update(member_cursor="", member_cursors=[""])
    await go("members")
    if route() == "members" and (me := ctx.get("me")) and me["admin"] and me["subject"] == actor:
        identity = f"{name}（{row['username']}）" if (name := row.get("full_name")) else row["username"]
        ctx["message"] = f"{identity} を削除しました。発行済みの個人トークンも利用できません。"


async def filter_members() -> None:
    """検索条件を変えるときは先頭のページに戻す。"""
    ctx.update(
        member_cursor="",
        member_cursors=[""],
        member_prefix=value("member-prefix"),
        member_admins=value("member-scope") == "admin",
    )
    target = "#/" + member_list_path(ctx["member_admins"])
    window.history.replaceState(None, "", target)
    ctx["loaded_hash"] = target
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
