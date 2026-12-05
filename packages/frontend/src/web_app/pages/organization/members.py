"""ユーザー管理画面の部品とルートを定義する。"""

from __future__ import annotations

from urllib.parse import urlencode

from apis import organization as organization_api
from components.members import invite_form, member_rows, members_view
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import ctx


async def load_members(_page: str) -> None:
    """管理者向けの利用者一覧を取得する。"""
    if ctx["me"]["admin"]:
        cursor = ctx.get("member_cursor", "")
        cursors = ctx.get("member_cursors", [""])
        ctx["members"] = await organization_api.members(urlencode({"cursor": cursor}))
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
        group="組織・管理",
        order=50,
        examples={
            "member": lambda: invite_form([example.PROJECT["id"]], expanded=True),
            "registered": lambda: member_rows(
                [{**example.USER, "username": "reader@example.com", "project": example.PROJECT["name"]}],
                "admin",
            ),
        },
        purpose="利用者を招待し、登録状況や管理者権限を管理します。",
    ),
)
