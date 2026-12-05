"""管理者が一人の利用者の権限と在籍状態を確認する。"""

from urllib.parse import unquote, urlencode

from apis import organization
from components.members import manage_member, management_view
from content import guide_examples as example
from routing.screen_registry import Screen
from runtime.portal_ui import ctx, route


async def load_member(page: str) -> None:
    """詳細を開くたびに対象と管理者権限を再確認する。"""
    subject = unquote(page.removeprefix("members/manage/"))
    data = await organization.members(urlencode({"subject_id": subject}))
    if page == route():
        ctx["managed_member"] = next((row for row in data["items"] if row["subject"] == subject), None)


SCREENS = (
    Screen(
        "members/manage/",
        "ユーザーの管理",
        management_view,
        load_member,
        parent="members",
        clear_on_load=("managed_member",),
        examples={
            "member-management": lambda: manage_member(
                {**example.USER, "username": "reader@example.com"}, "admin"
            )
        },
        primary_action="対象者の権限を確認して変更する。権限と在籍状態の変更は別々に確認する。",
        purpose="対象の利用者の管理者権限とアカウントを管理します。",
    ),
)
