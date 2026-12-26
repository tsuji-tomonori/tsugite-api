"""利用者の一覧と招待フォームを表示する。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from urllib.parse import quote

from actions.members import change_admin_role, filter_members, member_add, member_page, member_remove
from content.button_style import button_classes
from content.input_rules import input_rule
from js import document
from puepy import t
from routing.portal_navigation import go, load
from runtime.portal_ui import action, ctx

from components.controls import btn, field, link
from components.list_layout import result_table
from components.member_identity import full_name_cell
from components.operation_area import operation_area
from components.pagination import pagination
from components.work_tabs import route_tabs


def member_tabs(admins: bool) -> None:
    """ユーザーと管理者の一覧、属性の管理へ案内する。"""
    route_tabs(
        "利用者・組織の表示",
        "members?scope=admin" if admins else "members?scope=all",
        (
            ("members?scope=all", "ユーザー"),
            ("members?scope=admin", "管理者"),
            ("metadata", "属性一覧"),
        ),
    )


def invite_form(projects: Sequence[str], names: dict[str, str] | None = None) -> None:
    """登録先の指定と招待内容を別の欄に並べ、同じ所属を表示する。"""
    labels = names or {}
    initial = projects[0] if len(projects) == 1 else ""

    def select_project(event: Any) -> None:
        key = str(event.currentTarget.value)
        document.getElementById("member-project").value = key
        for index, project in enumerate(projects):
            document.getElementById(f"invite-target-{index}").ariaPressed = str(key == project).lower()

    with t.form(on_submit=action(member_add), classes="work-pair invite-form"):
        with t.section(classes="work-panel invite-destinations"):
            with t.h2():
                t.span("登録先")
                t.small(f"{len(projects)} 件")
            with t.div(classes="invite-list"):
                for index, project in enumerate(projects):
                    with t.button(
                        type="button",
                        value=project,
                        id=f"invite-target-{index}",
                        classes=button_classes("view"),
                        data_icon="team",
                        aria_pressed=str(initial == project).lower(),
                        on_click=select_project,
                    ):
                        with t.span():
                            t.strong(labels.get(project) or project)
                            if project in labels and labels[project] != project:
                                t.small(project)
        with t.section(classes="work-panel invite-person"):
            t.h2("招待する利用者", data_icon="team")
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
                options=[("", "登録先を選択してください"), *((p, labels.get(p) or p) for p in projects)],
                text=initial,
                on_change=select_project,
            )
            with t.dl(classes="work-fields"):
                t.dt("役割")
                t.dd("メンバー")
            t.p(
                "メールアドレスと氏名を入力し、登録先を確認してください。"
                if projects
                else "登録できるプロジェクトがありません。",
                classes="info-line",
            )
            with t.div(classes="btn-grouping invite-actions"):
                link("キャンセル", "members", button=True)
                t.button(
                    "追加する", type="submit", classes=button_classes("execute"), disabled=not projects
                )


def invite_link() -> None:
    """一覧を閲覧できる管理者にユーザーの招待画面を案内する。"""
    user = ctx.get("me") or {}
    if ctx.get("member_failure") != 403 and "members/create" in user.get("allowed_screens", ()):
        link("ユーザーを追加", "members/create", button=True)


def members_view() -> None:
    """利用者の一覧と管理操作を描画する。"""
    if ctx.get("member_failure") == 403:
        t.p("ユーザー一覧を閲覧する権限がありません。", role="alert")
        return
    data = ctx.get("members")
    member_tabs(bool(ctx.get("member_admins")))
    with t.form(
        classes="member-search", on_submit=action(filter_members), data_list_forget_return="true"
    ):
        field("ユーザー名の前方一致", "member-prefix", text=ctx.get("member_prefix", ""))
        field(
            "権限で絞り込み",
            "member-scope",
            options=[("", "すべて"), ("admin", "管理者")],
            text="admin" if ctx.get("member_admins") else "",
        )
        t.button("検索", type="submit", classes=button_classes("view"))
    if data is None:
        if ctx.get("member_failure") == 409:
            t.p("一覧の内容が変更されました。検索条件を保って先頭から読み直してください。", role="alert")
            btn("先頭から読み直す", filter_members, intent="view")
        else:
            t.p(
                "ユーザー一覧を読み込めませんでした。" + ctx.get("member_error", ""),
                role="alert",
                data_list_retry_pending="true",
            )
            btn("一覧を再試行", load, intent="view")
        return
    if not data["items"] and not data.get("next") and not ctx.get("member_cursor"):
        filtered = ctx.get("member_prefix") or ctx.get("member_admins")
        t.p(
            "条件に一致するユーザーはいません。" if filtered else "登録ユーザーはいません。",
            role="status",
        )
        return
    t.p(f"このページの該当ユーザー　{len(data['items'])}件", data_list_results="true")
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
                with t.td():
                    if row.get("admin"):
                        t.span("あり", classes="status-chip approved")
                    else:
                        t.span("なし", classes="muted")
                with t.td(), t.div(classes="btn-grouping"):
                    if not row.get("deleted"):
                        path = "member-profile/" + quote(row["subject"], safe="")
                        t.button(
                            "プロフィールを編集",
                            type="button",
                            classes=button_classes("view"),
                            data_list_row="#/" + path,
                            on_click=action(go, path),
                        )
                    link(
                        "権限・アカウントの詳細",
                        "members/manage/" + quote(row["subject"], safe=""),
                        resume=True,
                    )


def member_remove_dialog(row: dict[str, Any]) -> None:
    """対象と削除の影響をWeb画面で確認する。"""
    dialog_id = "member-remove-dialog"
    send = action(member_remove, row)

    def open_dialog(_event: Any) -> None:
        if not ctx["busy"]:
            document.getElementById(dialog_id).showModal()
            document.getElementById("member-remove-cancel").focus()

    def cancel(event: Any) -> None:
        event.preventDefault()
        if not ctx["busy"]:
            document.getElementById(dialog_id).close()
            document.getElementById("member-remove-open").focus()

    def submit(event: Any) -> None:
        event.preventDefault()
        selected = ctx.get("managed_member")
        dialog = document.getElementById(dialog_id)
        if not ctx["busy"] and dialog.open and selected and selected["subject"] == row["subject"]:
            send(event)

    t.button(
        "削除",
        id="member-remove-open",
        type="button",
        classes=button_classes("danger"),
        on_click=open_dialog,
    )
    with t.dialog(
        id=dialog_id,
        classes="managed-grants-dialog",
        aria_labelledby="member-remove-title",
        on_cancel=cancel,
    ):
        t.h3("利用者の削除を確認", id="member-remove-title")
        t.p("対象：" + row["username"])
        if full_name := row.get("full_name"):
            t.p("氏名：" + full_name)
        if email := row.get("email"):
            t.p("連絡先：" + email)
        t.p("所属プロジェクト：" + (row.get("project") or "未確認"))
        t.p("削除した利用者はログインできなくなります。")
        t.p("発行済みの個人トークンも使えなくなります。")
        t.p("同じメールアドレスを再登録しても既存の利用権は復元されません。")
        with t.form(id="member-remove-form", on_submit=submit), t.div(classes="actions"):
            t.button(
                "キャンセル",
                id="member-remove-cancel",
                type="button",
                classes=button_classes("view"),
                on_click=cancel,
            )
            t.button("削除する", type="submit", classes=button_classes("danger"))


def manage_member(row: dict[str, Any], subject: str) -> None:
    """選択した利用者と現在の権限を表示してから管理操作を案内する。"""
    t.h2(row["username"])
    with t.section(aria_label="アカウントと現在の権限"):
        if name := row.get("full_name"):
            t.p("氏名：" + name)
        t.p("アカウント：" + row["username"])
        if (email := row.get("email")) and email != row["username"]:
            t.p("メールアドレス：" + email)
        t.p("管理者権限　" + ("あり" if row.get("admin") else "なし"))
        project = row.get("project")
        t.p("所属プロジェクト：" + (project or "未記録"))
    with operation_area("管理権限・アカウントの変更"):
        if not row.get("deleted"):
            btn(
                "管理者権限を剥奪" if row.get("admin") else "管理者権限を付与",
                change_admin_role,
                row,
                intent="danger",
            )
        if row["subject"] != subject:
            member_remove_dialog(row)


def management_view() -> None:
    """現在も閲覧・管理できる利用者だけを表示する。"""
    if row := ctx.get("managed_member"):
        manage_member(row, ctx["me"]["subject"])
    else:
        t.p("対象の利用者を確認できません。")
