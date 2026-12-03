"""ユーザー管理画面の部品とルートを定義する。"""

from __future__ import annotations

from components.members import invite_form, member_rows, members_view
from content import guide_examples as example
from routing.screen_registry import Screen

from .data import load_members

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
    ),
)
