"""利用申請の商品情報とフォームを表示する。"""

from __future__ import annotations

from typing import Any

from actions.application import apply
from content.input_rules import input_rule
from js import document
from puepy import t
from runtime.portal_ui import ctx

from components import product_views
from components.controls import btn, field


def application_page() -> None:
    """読み込み状態に応じて申請欄を表示する。"""
    a = ctx["detail"]
    if not a:
        t.p("APIを読み込み中…")
        return
    t.h2(a["name"])
    t.a("APIの詳細に戻る", href="#/api/" + a["id"])
    if not a["published"]:
        t.p("このAPIは現在、新規の利用申請を受け付けていません。")
        return
    previous = ctx.get("reapply_source")
    if previous == {}:
        t.p("申請状態または利用条件が変わったため、この申請を再開できません。")
        return
    if previous:
        t.p(
            "前回の却下理由　" + (previous.get("decision_reason") or "理由の記録なし"),
            classes="decision",
        )
    application_panel(a, ctx["me"], ctx.get("application_env", ""), previous)


def application_panel(
    a: dict[str, Any], me: dict[str, Any], environment: str = "", previous: dict[str, Any] | None = None
) -> None:
    """対象と利用条件を入力する欄を組み立てる。"""

    previous = previous or {}
    projects = [p for p in me["projects"] if p != me["personal_project"]]

    def project_changed(event: Any) -> None:
        control = document.getElementById("grant-kind")
        personal = event.target.value == me["personal_project"]
        control.disabled = personal
        if personal:
            control.value = "personal"

    with t.section(classes="box"):
        field(
            "利用プロジェクト",
            "project",
            text=previous.get("project", ""),
            on_change=project_changed,
            required=input_rule("project"),
            options=[(p, p) for p in projects] + [(me["personal_project"], "個人ワークスペース")],
        )
        field(
            "申請対象",
            "grant-kind",
            disabled=not projects or previous.get("project") == me["personal_project"],
            text="personal" if previous.get("subject") or not projects else "project",
            required=input_rule("grant-kind"),
            options=[("project", "プロジェクト全員"), ("personal", "自分だけ")],
        )
        product_views.application_form(a, field, previous.get("environment", environment))
        field(
            "利用目的",
            "reason",
            text=previous.get("reason", ""),
            textarea=True,
            required=input_rule("reason"),
        )
        btn("申請する", apply, a, intent="execute")
