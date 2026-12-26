"""利用者プロフィールの編集欄を表示する。"""

from __future__ import annotations

from typing import Any
from urllib.parse import unquote

from actions.profile import load_profile, profile_endpoint, save
from content.input_rules import input_rule
from js import document
from puepy import t
from runtime.portal_ui import ctx, route

from components.controls import btn, field, link
from components.work_tabs import panel_tabs
from components.workspace_views import unit_paths


def update_preview(_event: Any) -> None:
    """表示名が空の場合はヘッダーと同じく氏名を使い、同じ名前は一度だけ表示する。"""
    display = str(document.getElementById("profile-display-name").value).strip()
    full = str(document.getElementById("profile-full-name").value).strip()
    label = display or full
    document.getElementById("profile-display-name-preview").textContent = label or "未入力"
    subtitle = document.getElementById("profile-full-name-preview")
    subtitle.textContent = full or "未入力"
    subtitle.hidden = label == full
    document.getElementById("profile-initial").textContent = label[:1].upper() or "?"


def view() -> None:
    """本人または管理対象者のプロフィールを表示する。"""
    page = route()
    if page != "profile" and not ctx["me"]["admin"]:
        t.p("プロフィールの管理には管理者の権限が必要です。")
        return
    profile = ctx.get("member_profile")
    if profile is None:
        return
    directory = ctx.get("profile_directory")
    subject = ctx["me"]["subject"] if page == "profile" else unquote(page.partition("/")[2])
    panels = [("profile-basics", "基本情報")]
    if directory:
        panels.append(("profile-affiliations", "所属・役割"))
    allowed = ctx["me"].get("allowed_screens", ()) if page == "profile" else ()
    security = [key for key in ("keys", "logs") if key in allowed]
    if security:
        panels.append(("profile-security", "セキュリティ"))
    if len(panels) > 1:
        panel_tabs("プロフィールの表示", panels)
    with t.div(classes="work-pair", id="profile-basics"):
        with t.section(classes="work-panel profile-fields"):
            t.h2("基本情報", data_icon="team")
            t.p("メールアドレス　" + (profile["email"] or "—"))
            with t.div(on_input=update_preview):
                field(
                    "氏名",
                    "profile-full-name",
                    text=profile["full_name"] or "",
                    required=input_rule("profile-full-name"),
                )
                field(
                    "表示名",
                    "profile-display-name",
                    text=profile["display_name"] or "",
                    required=input_rule("profile-display-name"),
                )
            with t.div(classes="btn-grouping"):
                btn("再読み込み", load_profile, page, intent="view")
                btn("保存する", save, profile_endpoint(page), profile["revision"], intent="execute")
        with t.section(classes="work-panel profile-preview", aria_label="プロフィールのプレビュー"):
            t.h2("表示のプレビュー", data_icon="team")
            label = profile["display_name"] or profile["full_name"] or ""
            t.span(label[:1].upper() or "?", aria_hidden="true", classes="avatar", id="profile-initial")
            t.strong(label or "未入力", id="profile-display-name-preview")
            t.span(
                profile["full_name"] or "未入力",
                id="profile-full-name-preview",
                hidden=label == (profile["full_name"] or ""),
            )
            if directory:
                units = {u["id"]: u["name"] for u in directory["units"]}
                affiliations = (
                    directory["my_units"]
                    if page == "profile"
                    else [m["unit_id"] for m in directory["memberships"] if m["subject"] == subject]
                )
                t.small(" / ".join(sorted(units.get(key, key) for key in affiliations)), classes="muted")
    if directory:
        with t.div(id="profile-affiliations", hidden=True):
            person_metadata(directory, subject)
    if security:
        with t.section(id="profile-security", classes="work-panel", hidden=True):
            t.h2("セキュリティ", data_icon="shield")
            if "keys" in security:
                t.p("発行済みのAPIキーと利用範囲を確認し、不要になったキーを失効できます。")
                link("認証情報を管理", "keys", button=True)
            if "logs" in security:
                t.p("自分のAPI呼び出しとその結果を確認できます。")
                link("アクセスログを確認", "logs", button=True)


def person_metadata(directory: dict[str, Any], subject: str) -> None:
    """所属する属性値とグループ内の役割を表示する。"""
    units = {unit["id"]: unit for unit in directory["units"]}
    paths = unit_paths(units)
    rows = {r["unit_id"]: r for r in directory["memberships"] if r["subject"] == subject}
    if subject == ctx["me"]["subject"]:
        for key in directory["my_units"]:
            rows.setdefault(key, {})
    with t.section(classes="box"):
        t.h2("利用者のメタデータ")
        with t.div(classes="resource-table"), t.table(aria_label="利用者のメタデータ"):
            with t.thead(), t.tr():
                for label in ("項目", "設定されている値", "グループ内の役割"):
                    t.th(label, scope="col")
            with t.tbody():
                for item in directory["metadata_fields"]:
                    for key in sorted(rows, key=lambda k: paths.get(k, k)):
                        if units.get(key, {}).get("kind") != item["key"]:
                            continue
                        with t.tr():
                            t.th(item["label"], scope="row")
                            t.td(paths[key])
                            row = rows[key]
                            t.td(
                                " / ".join(
                                    filter(
                                        None, ["リーダー" if row.get("leader") else "", row.get("title")]
                                    )
                                )
                                or "—"
                            )
        if not rows:
            t.p("設定されている値はありません。")
