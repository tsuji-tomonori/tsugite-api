"""ユーザー管理画面の部品とルートを定義する。"""

from __future__ import annotations

from urllib.parse import urlencode

from apis import client
from apis import organization as organization_api
from components.members import invite_form, invite_link, member_rows, members_view
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_members(_page: str) -> None:
    """管理者向けの利用者一覧を取得する。"""
    for key in ("members", "member_failure", "member_error"):
        ctx.pop(key, None)
    if not ctx["me"]["admin"]:
        ctx["member_failure"] = 403
        return
    cursor = ctx.get("member_cursor", "")
    cursors = ctx.get("member_cursors", [""])
    try:
        ctx["members"] = await organization_api.members(
            urlencode(
                {
                    "cursor": cursor,
                    **({"prefix": ctx["member_prefix"]} if ctx.get("member_prefix") else {}),
                    **({"admins_only": "true"} if ctx.get("member_admins") else {}),
                }
            )
        )
    except client.ResponseError as exc:
        if exc.status is not None and exc.status not in (403, 409) and exc.status < 500:
            raise
        ctx.update(member_failure=exc.status, member_error=str(exc))
        return
    index = cursors.index(cursor) if cursor in cursors else 0
    following = ctx["members"]["next"]
    if not following or cursors[index + 1 : index + 2] != [following]:
        cursors = [*cursors[:index], cursor, *([following] if following else [])]
    ctx["member_cursors"] = cursors


SCREENS = (
    Screen(
        "members",
        "ユーザー管理",
        members_view,
        load_members,
        heading_action=invite_link,
        group="組織・管理",
        order=50,
        examples={
            "member": lambda: invite_form([example.PROJECT["id"]]),
            "registered": lambda: member_rows(
                [{**example.USER, "username": "reader@example.com", "project": example.PROJECT["name"]}],
                "admin",
            ),
        },
        primary_action="対象者を検索して詳細を開く。",
        purpose="登録済みの利用者と管理者権限を確認・管理します。",
    ),
)
