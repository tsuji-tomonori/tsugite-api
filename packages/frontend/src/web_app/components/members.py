"""利用者の一覧と招待フォームを表示する。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from urllib.parse import quote

from actions.members import change_admin_role, filter_members, member_add, member_page, member_remove
from content.button_style import button_classes
from content.input_rules import input_rule
from puepy import t
from routing.portal_navigation import go
from runtime.portal_ui import action, ctx

from components.controls import btn, field, link
from components.list_layout import result_table
from components.member_identity import full_name_cell
from components.operation_area import operation_area
from components.pagination import pagination


def invite_form(projects: Sequence[str]) -> None:
    """利用者の招待フォームを描画する。"""
    with t.form(on_submit=action(member_add)):
        field(
            "ユーザー名（メールアドレス）",
            "member-email",
            required=input_rule("member-email"),
        )
        field("氏名", "member-full-name", required=input_rule("member-full-name"))
        field(
            "表示名",
            "member-display-name",
            required=input_rule("member-display-name"),
        )
        field(
            "所属プロジェクト",
            "member-project",
            options=[(p, p) for p in projects],
        )
        t.button("追加する", type="submit", classes=button_classes("execute"))


def members_view() -> None:
    """利用者の一覧と管理操作を描画する。"""
    data = ctx["members"]
    with t.div(classes="list-tools"):
        link("ユーザーを追加", "members/create", button=True)
    with t.form(on_submit=action(filter_members)):
        field("ユーザー名の前方一致", "member-prefix", text=ctx.get("member_prefix", ""))
        field(
            "権限で絞り込み",
            "member-scope",
            options=[("", "すべて"), ("admin", "管理者")],
            text="admin" if ctx.get("member_admins") else "",
        )
        t.button("検索", type="submit", classes=button_classes("view"))
    t.p(f"このページの該当ユーザー　{len(data['items'])}件")
    if not data["items"] and data.get("next"):
        t.p("次のページにも検索対象のユーザーがいます。")
    member_rows(data["items"], ctx["me"]["subject"])
    cursors = ctx.get("member_cursors", [""])
    cursor = ctx.get("member_cursor", "")
    current = cursors.index(cursor) + 1 if cursor in cursors else 1
    pagination("登録ユーザーのページ", current, len(cursors), lambda n: member_page(cursors[n - 1]))


def member_rows(rows: list[dict[str, Any]], subject: str) -> None:
    """登録ユーザーの所属と操作を表示する。"""
    with result_table(
        "登録ユーザー",
        ("ユーザー名", "氏名", "メールアドレス", "所属プロジェクト", "管理者権限", "操作"),
    ):
        for row in rows:
            with t.tr():
                t.th(row["username"], scope="row")
                full_name_cell(row)
                t.td(row.get("email") if row.get("email") and row["email"] != row["username"] else "—")
                t.td(row.get("project") or "—")
                t.td("あり" if row.get("admin") else "なし")
                with t.td(), t.div(classes="btn-grouping"):
                    if not row.get("deleted"):
                        btn(
                            "プロフィールを編集",
                            go,
                            "member-profile/" + quote(row["subject"], safe=""),
                            intent="view",
                        )
                    link("権限・アカウントの詳細", "members/manage/" + quote(row["subject"], safe=""))


def manage_member(row: dict[str, Any], subject: str) -> None:
    """選択した利用者と現在の権限を表示してから管理操作を案内する。"""
    t.h2(row["username"])
    t.p("管理者権限　" + ("あり" if row.get("admin") else "なし"))
    with operation_area("管理権限・アカウントの変更"):
        if not row.get("deleted"):
            btn(
                "管理者権限を剥奪" if row.get("admin") else "管理者権限を付与",
                change_admin_role,
                row,
                intent="danger",
            )
        if row["subject"] != subject:
            btn("削除", member_remove, row, intent="danger")


def management_view() -> None:
    """現在も閲覧・管理できる利用者だけを表示する。"""
    if row := ctx.get("managed_member"):
        manage_member(row, ctx["me"]["subject"])
    else:
        t.p("対象の利用者を確認できません。")
