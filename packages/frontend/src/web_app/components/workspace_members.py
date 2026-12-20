"""組織の所属メンバーと編集欄を表示する。"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import nullcontext
from typing import Any
from urllib.parse import urlencode

from apis import client
from apis import organization as organization_api
from js import document, window
from puepy import t
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, value

from components.controls import btn, field, link
from components.member_identity import full_name_cell, person_label
from components.workspace_views import unit_paths, url


def members_view(root: str, unit: dict[str, Any], data: dict[str, Any]) -> None:
    """直接所属するメンバーを表で表示する。"""
    key = unit["id"]
    rows = [r for r in data["memberships"] if r["unit_id"] == key]
    people = {u["subject"]: u for u in data["users"]}

    async def remove(row: dict[str, Any]) -> None:
        if window.confirm(
            f"{unit['name']} から {person_label({**people.get(row['subject'], {}), **row})} の所属を解除しますか？"
        ):
            params = urlencode({"unit_id": key, "subject": row["subject"]})
            await organization_api.remove_affiliation(params)
            await load()
            ctx["message"] = "所属を解除しました"

    with t.section(classes="box"):
        with t.div(classes="results-head"):
            t.h3("直接の所属メンバー")
            if data["admin"]:
                link("メンバーを追加", url(root, "member", key), button=True)
        if not rows:
            t.p("表示できるメンバーはいません。")
            return
        with (
            t.div(classes="resource-table membership-table", tabindex="0"),
            t.table(aria_label="直接の所属メンバー"),
        ):
            with t.thead(), t.tr():
                for label in ("ユーザー名", "氏名", "メールアドレス", "担当ロール"):
                    t.th(label, scope="col")
                if data["admin"]:
                    t.th("操作", scope="col")
            with t.tbody():
                for row in rows:
                    subject = row["subject"]
                    person = {**people.get(subject, {}), **row}
                    username = person.get("username")
                    email = person.get("email")
                    if "email" not in person and username and "@" in username:
                        email = username
                    with t.tr():
                        t.td(username or subject)
                        full_name_cell(person)
                        t.td(email or "—")
                        with t.td():
                            t.strong("リーダー" if row["leader"] else "メンバー")
                            if row.get("title"):
                                t.div(row["title"], classes="muted")
                        if data["admin"]:
                            with t.td(), t.div(classes="membership-actions"):
                                link("所属を編集", url(root, "member", key, subject), button=True)
                                btn("所属を解除", remove, row, intent="danger")


def affiliation_labels(
    selected: str, rows: list[dict[str, Any]], units: dict[str, dict[str, Any]], paths: dict[str, str]
) -> list[str]:
    """対象者について取得できた所属だけを、階層と役割で表示する。"""
    labels = []
    for row in rows:
        unit = units.get(row["unit_id"])
        if row["subject"] != selected or not unit or unit["kind"] not in ("department", "project"):
            continue
        kind = "部署" if unit["kind"] == "department" else "プロジェクト"
        role = "リーダー" if row["leader"] else "メンバー"
        title = f"・{row['title']}" if row.get("title") else ""
        labels.append(f"{kind}：{paths[unit['id']]}（{role}{title}）")
    return sorted(labels)


def affiliation_preview(
    data: dict[str, Any], selected: str
) -> tuple[Callable[[], None], Callable[[Any], None]]:
    """準備した部署階層で所属追加の参照欄を描画し、選択者の表示だけを更新する。"""
    units = {u["id"]: u for u in data.get("units", ())}
    paths = unit_paths(units)
    departments = sorted(paths[k] for k, unit in units.items() if unit["kind"] == "department")

    def labels(subject: str) -> list[str]:
        if not subject:
            return ["ユーザーを選ぶと、確認できる所属を表示します。"]
        return affiliation_labels(subject, data["memberships"], units, paths) or [
            "この画面で確認できる所属はありません。"
        ]

    def update(event: Any) -> None:
        items = []
        for text in labels(str(event.target.value)):
            item = document.createElement("li")
            item.textContent = text
            items.append(item)
        document.getElementById("org-current-affiliations").replaceChildren(*items)

    def draw() -> None:
        with t.aside(classes="box", aria_label="所属追加の参考"):
            t.h3("現在の所属・兼務")
            t.p("確認できる所属だけを表示します。外部で管理される所属などは表示されない場合があります。")
            with t.ul(id="org-current-affiliations", aria_live="polite"):
                for text in labels(selected):
                    t.li(text)
            t.h3("閲覧できる部署階層")
            if departments:
                with t.ul():
                    for path in departments:
                        t.li(path)
            else:
                t.p("この画面で確認できる部署はありません。")

    return draw, update


def affiliation_editor(
    root: str,
    unit: dict[str, Any],
    data: dict[str, Any],
    subject: str | None,
    *,
    draft: dict[str, Any] | None = None,
) -> None:
    """対象者の所属とリーダー設定を編集する欄を描画する。"""
    key = unit["id"]
    members = {r["subject"]: r for r in data["memberships"] if r["unit_id"] == key}
    if subject is not None and subject not in members:
        t.p("所属が見つかりません。")
        return
    row = members.get(subject, {})
    if draft is None:
        draft = ctx.get("member_form", {})
    names = {u["subject"]: person_label(u) for u in data["users"]}
    names.update(draft.get("names", {}))
    detail = url(root, "detail", key)

    async def more() -> None:
        params = urlencode({"cursor": draft.get("next", "")})
        response = await organization_api.members(params)
        names.update({u["subject"]: person_label(u) for u in response["items"] if not u.get("deleted")})
        ctx["member_form"] = {
            "names": names,
            "next": response["next"],
            "subject": value("org-subject"),
            "title": value("org-title"),
            "role": value("org-leader"),
        }

    async def save() -> None:
        selected = subject or value("org-subject")
        if not selected:
            raise client.InputError("ユーザーを選択してください")
        await organization_api.save_affiliation(
            {
                "subject": selected,
                "unit_id": key,
                "title": value("org-title"),
                "leader": value("org-leader") == "yes",
            }
        )
        await go(detail)
        ctx["message"] = "所属と役職を保存しました"

    selected = draft.get("subject", "")
    preview, update = (
        affiliation_preview(data, selected)
        if subject is None and root in ("departments", "projects")
        else (None, None)
    )
    with t.section(classes="box paired-layout" if preview else "box"):
        with t.div() if preview else nullcontext():
            if subject is None:
                choices = sorted(
                    ((s, n) for s, n in names.items() if s not in members), key=lambda p: p[1]
                )
                field(
                    "ユーザー",
                    "org-subject",
                    options=[("", "選択してください"), *choices],
                    text=selected,
                    on_change=update,
                )
                if "next" not in draft or draft["next"]:
                    with t.div(classes="field-actions"):
                        btn(
                            "ユーザーをさらに読み込む" if draft else "登録ユーザーを読み込む",
                            more,
                            intent="view",
                        )
            else:
                t.p("ユーザー　" + names.get(subject, person_label(row)))
            field(
                "グループ内の役割" if root.startswith("attributes/") else "役職",
                "org-title",
                text=draft.get("title", row.get("title", "")),
                placeholder="例　課長",
            )
            field(
                "メンバーの閲覧権限" if root.startswith("attributes/") else "管理権限",
                "org-leader",
                options=[("no", "メンバー"), ("yes", "リーダー")],
                text=draft.get("role", "yes" if row.get("leader") else "no"),
            )
            with t.div(classes="btn-grouping"):
                btn("所属を保存", save, intent="execute")
                link("キャンセル", detail, button=True)
        if preview:
            preview()
