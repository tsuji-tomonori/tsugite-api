"""利用申請の商品情報とフォームを表示する。"""

from __future__ import annotations

from typing import Any

from actions.application import apply
from content.application_status import active_applications, application_targets
from content.input_rules import input_rule
from content.portal_labels import LABEL
from js import document
from puepy import t
from runtime.portal_ui import ctx, value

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
    application_panel(a, ctx["me"], ctx.get("application_env", ""), previous, ctx["rights"])


def application_panel(
    a: dict[str, Any],
    me: dict[str, Any],
    environment: str = "",
    previous: dict[str, Any] | None = None,
    rights: list[dict[str, Any]] | None = None,
) -> None:
    """対象と利用条件を入力する欄を組み立てる。"""

    previous = previous or {}
    projects = [p for p in me["projects"] if p != me["personal_project"]]

    active = active_applications(a, rights or [], me["subject"])
    if not any(target not in active for target in application_targets(a, me)):
        t.p("申請できる対象はありません。")
        for existing_status in sorted(set(active.values())):
            t.span(LABEL[existing_status], classes="pill " + existing_status)
        t.a("申請の状況を確認する", href="#/mine")
        return
    project = previous.get("project") or (projects or [me["personal_project"]])[0]
    personal = bool(previous.get("subject")) or project == me["personal_project"]
    env = previous.get("environment", environment)
    if env not in a["environments"]:
        env = a["environments"][0]

    def selection_changed(event: Any) -> None:
        if event.target.id not in ("project", "grant-kind", "environment"):
            return
        status = active.get((value("project"), value("grant-kind") == "personal", value("environment")))
        document.getElementById("application-submit").hidden = bool(status)
        document.getElementById("application-existing").hidden = not status
        document.getElementById("application-status").textContent = LABEL[status] if status else ""

    def project_changed(event: Any) -> None:
        control = document.getElementById("grant-kind")
        personal = event.target.value == me["personal_project"]
        control.disabled = personal
        if personal:
            control.value = "personal"

    with t.section(classes="box", on_change=selection_changed):
        field(
            "利用プロジェクト",
            "project",
            text=project,
            on_change=project_changed,
            required=input_rule("project"),
            options=[(p, p) for p in projects] + [(me["personal_project"], "個人ワークスペース")],
        )
        field(
            "申請対象",
            "grant-kind",
            disabled=project == me["personal_project"],
            text="personal" if personal else "project",
            required=input_rule("grant-kind"),
            options=[("project", "プロジェクト全員"), ("personal", "自分だけ")],
        )
        product_views.application_form(a, field, env)
        status = active.get((project, personal, env))
        with t.div(id="application-existing", hidden=not status, aria_live="polite"):
            t.p(LABEL[status] if status else "", id="application-status")
            t.a("申請の状況を確認する", href="#/mine")
        with t.div(id="application-submit", hidden=bool(status)):
            field(
                "利用目的",
                "reason",
                text=previous.get("reason", ""),
                textarea=True,
                required=input_rule("reason"),
            )
            btn("申請する", apply, a, intent="execute")
