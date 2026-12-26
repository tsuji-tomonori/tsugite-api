"""利用申請の商品情報とフォームを表示する。"""

from __future__ import annotations

from contextlib import nullcontext
from typing import Any

from actions.application import apply
from content.application_status import active_applications, application_targets
from content.button_style import button_classes
from content.input_rules import input_rule
from content.portal_labels import LABEL
from js import document
from puepy import t
from routing.portal_navigation import go
from runtime.portal_ui import action, ctx, value

from components import product_views
from components.controls import btn, field
from components.work_tabs import choice_tabs


def application_page() -> None:
    """読み込み状態に応じて申請欄を表示する。"""
    a = ctx["detail"]
    if not a:
        t.p("APIを読み込み中…")
        return
    detail = "api/" + a["id"]

    async def return_to_detail() -> None:
        await go(detail, focus_heading=True)

    with t.div(classes="application-heading"):
        with t.div(classes="product-cell"):
            t.span("", classes="product-symbol", data_icon="box", aria_hidden="true")
            with t.div():
                t.h2(a["name"])
                t.small(a.get("owner", ""), classes="muted")
        t.a("APIの詳細に戻る", href="#/" + detail, on_click=action(return_to_detail))
    if not a["published"]:
        t.p("このAPIは現在、新規の利用申請を受け付けていません。")
        return
    previous = ctx.get("reapply_source")
    if previous == {}:
        t.p("申請状態または利用条件が変わったため、この申請を再開できません。")
        return
    application_panel(
        a, ctx["me"], ctx.get("application_env", ""), previous, ctx["rights"], show_summary=True
    )


def summary_values(
    asset: dict[str, Any], project: str, personal: bool, env: str, own_workspace: str
) -> tuple[tuple[str, str, str], ...]:
    """既存の選択と商品が公開している承認設定から、確定前に読める内容を返す。"""
    offer = asset.get("offers", {}).get(env, {})
    route = offer.get("route", "legacy")
    if route == "custom":
        approval = " → ".join(product_views.step_label(step) for step in offer.get("steps", []))
    elif route == "flow":
        approval = "商品に設定された経路（適用される段階は申請後に確認）"
    elif route == "legacy":
        approval = "商品共通の承認ルール（実際の状態は申請後に確認）"
    else:
        approval = product_views.ROUTES.get(route, "")
    return (
        ("product", "商品", asset["name"]),
        ("project", "利用プロジェクト", "個人ワークスペース" if project == own_workspace else project),
        ("target", "申請対象", "自分だけ" if personal else "プロジェクト全員"),
        ("environment", "利用環境", product_views.ENV[env]),
        ("approval", "承認経路", approval or "承認経路は申請後に確認"),
    )


def application_panel(
    a: dict[str, Any],
    me: dict[str, Any],
    environment: str = "",
    previous: dict[str, Any] | None = None,
    rights: list[dict[str, Any]] | None = None,
    *,
    show_summary: bool = False,
) -> None:
    """対象と利用条件を入力する欄を組み立てる。"""

    previous = previous or {}
    projects = [p for p in me["projects"] if p != me["personal_project"]]

    rejection = (
        "前回の却下理由　" + (previous.get("decision_reason") or "理由の記録なし")
        if show_summary and previous
        else ""
    )
    active = active_applications(a, rights or [], me["subject"])
    if not any(target not in active for target in application_targets(a, me)):
        if rejection:
            t.p(rejection, classes="decision")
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
        if event.target.id not in ("project", "grant-kind", "environment") and not str(
            event.target.id
        ).startswith("grant-kind-tab-"):
            return
        selected_project, one, selected_env = (
            value("project"),
            value("grant-kind") == "personal",
            value("environment"),
        )
        status = active.get((selected_project, one, selected_env))
        document.getElementById("application-submit").hidden = bool(status)
        if show_summary:
            document.getElementById("application-purpose").hidden = bool(status)
            for key, _, text in summary_values(
                a, selected_project, one, selected_env, me["personal_project"]
            ):
                document.getElementById("application-summary-" + key).textContent = text
        document.getElementById("application-existing").hidden = not status
        document.getElementById("application-status").textContent = LABEL[status] if status else ""

    def project_changed(event: Any) -> None:
        control = document.getElementById("grant-kind")
        personal = event.target.value == me["personal_project"]
        control.disabled = personal
        if personal:
            control.value = "personal"
        if show_summary:
            for target in ("personal", "project"):
                option = document.getElementById("grant-kind-tab-" + target)
                option.disabled = personal
                option.ariaPressed = str(control.value == target).lower()

    def purpose() -> None:
        field(
            "利用目的",
            "reason",
            text=previous.get("reason", ""),
            textarea=True,
            required=input_rule("reason"),
        )

    status = active.get((project, personal, env))
    with t.section(
        classes="paired-layout application-layout" if show_summary else "box",
        on_change=selection_changed,
    ):
        if rejection:
            t.p(rejection, classes="decision application-rejection")
        with t.div(classes="box application-fields") if show_summary else nullcontext():
            field(
                "利用プロジェクト",
                "project",
                text=project,
                on_change=project_changed,
                required=input_rule("project"),
                options=[(p, p) for p in projects] + [(me["personal_project"], "個人ワークスペース")],
            )
            targets = [("project", "プロジェクト全員"), ("personal", "自分だけ")]
            selected = "personal" if personal else "project"
            fixed = project == me["personal_project"]
            with t.div(classes="application-target") if show_summary else nullcontext():
                switch = None
                if show_summary:
                    t.strong("申請対象", classes="target-caption")
                    switch = choice_tabs(
                        "grant-kind",
                        "申請対象",
                        targets[::-1],
                        selected,
                        selection_changed,
                        disabled=fixed,
                    )
                field(
                    "申請対象",
                    "grant-kind",
                    disabled=fixed,
                    text=selected,
                    required=input_rule("grant-kind"),
                    options=targets,
                    on_change=switch,
                )
            product_views.application_form(a, field, env)
            if show_summary:
                with t.div(id="application-purpose", hidden=bool(status)):
                    purpose()
        if show_summary:
            with t.aside(
                id="application-summary",
                classes="box application-summary",
                aria_labelledby="application-summary-heading",
            ):
                t.h2(
                    "申請内容の確認",
                    id="application-summary-heading",
                    classes="panel-heading",
                    data_icon="clipboard",
                )
                with t.dl(aria_live="polite", aria_atomic="true"):
                    for key, label, text in summary_values(
                        a, project, personal, env, me["personal_project"]
                    ):
                        t.dt(label)
                        t.dd(text, id="application-summary-" + key)
        with t.div(classes="application-actions") if show_summary else nullcontext():
            with t.div(id="application-existing", hidden=not status, aria_live="polite"):
                t.p(LABEL[status] if status else "", id="application-status")
                t.a("申請の状況を確認する", href="#/mine")
            with t.div(id="application-submit", hidden=bool(status)):
                if not show_summary:
                    purpose()
                if show_summary:
                    t.a("キャンセル", href="#/api/" + a["id"], classes=button_classes("view"))
                btn("申請する", apply, a, intent="execute")
