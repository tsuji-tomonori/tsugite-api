"""使い方ガイドの一覧と記事を描画する。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from content.button_style import button_classes
from content.guide_content import BY_ID, GUIDES, QUICK_STARTS, audiences
from content.guide_features import FEATURES
from content.guide_page_paths import preview_url
from content.guide_search import search
from content.guide_workflows import ROLES as WORKFLOW_ROLES
from content.guide_workflows import WORKFLOWS
from content.input_rules import input_rule
from js import document
from puepy import t

from components.guide_preview import step_preview
from components.guide_start import quick_start
from components.guide_video import video_button
from components.list_layout import disclosure, result_table

ROLES = ("すべて", "利用者", "提供者", "管理者")


def index(ctx: dict[str, Any], routes: dict[str, Any]) -> None:
    """検索可能なガイド一覧を表示する。"""
    query = ctx.get("guide_query", "")
    role = ctx.get("guide_role", ROLES[0])

    def update(event: Any) -> None:
        event.preventDefault()
        ctx["guide_query"] = str(document.getElementById("guide-query").value)
        ctx["guide_role"] = str(document.getElementById("guide-role").value)
        matches = search(ctx["guide_query"], ctx["guide_role"])
        grid = document.getElementById("guide-grid")
        visible = {g.id for g in matches}
        for g in GUIDES:
            document.getElementById("guide-card-" + g.id).hidden = g.id not in visible
        for g in matches:
            grid.appendChild(document.getElementById("guide-card-" + g.id))
        document.getElementById("guide-count").textContent = f"{len(matches)}件"
        document.getElementById("guide-empty").hidden = bool(matches)
        document.getElementById("guide-clear").hidden = not (
            ctx["guide_query"] or ctx["guide_role"] != ROLES[0]
        )

    def reset(event: Any) -> None:
        document.getElementById("guide-query").value = ""
        document.getElementById("guide-role").value = ROLES[0]
        update(event)
        document.getElementById("guide-query").closest("details").open = True
        document.getElementById("guide-query").focus()

    def submit(event: Any) -> None:
        update(event)
        panel = event.currentTarget.closest("details")
        panel.open = False
        panel.querySelector("summary").focus()

    user = ctx.get("me") or {}
    quick_start(user, routes)
    mode = str(document.documentElement.getAttribute("data-mode")) if document else "auto"
    with t.details(classes="box guide-workflows"):
        t.summary("業務の流れを役割別に確認する")
        t.p(
            "担当を切り替える場面では、確認する人と結果を示しています。例にある商品名や所属は自分の対象に置き換えてください。"
        )
        video_button("全20編を続けて見る", user=user, edition="all")
        for actor, label in WORKFLOW_ROLES.items():
            with t.section():
                t.h2(label)
                video_button(label + "の動画を続けて見る", user=user, edition=actor)
                for chapter, workflow in enumerate(WORKFLOWS, 1):
                    if workflow.role != actor:
                        continue
                    with t.details():
                        t.summary(workflow.title)
                        video_button(f"第{chapter:02}編を動画で見る", user=user, edition=f"{chapter:02}")
                        with t.ol():
                            for identity, text in workflow.points:
                                with t.li(id="workflow-" + identity):
                                    t.span(text)
                                    article_id, _, number = identity.partition("-")
                                    if number.isdigit() and article_id in BY_ID:
                                        t.a(
                                            f"記事の手順{number}の画面例（別タブ）",
                                            href=preview_url(identity, mode),
                                            data_guide_page=identity,
                                            target="_blank",
                                            rel="noopener",
                                            aria_label=f"{BY_ID[article_id].title}の手順{number}の画面例（別タブ）",
                                        )

    results = search(query, role)
    with t.div(classes="list-tools"):
        with t.div(classes="list-count"):
            t.h2("目的別の個別マニュアル")
            t.span(f"{len(results)}件", id="guide-count", role="status")
            t.button(
                "条件をクリア",
                id="guide-clear",
                hidden=not (query or role != ROLES[0]),
                type="button",
                classes=button_classes("view"),
                on_click=reset,
            )
        with disclosure("検索条件", resume=True):
            with t.form(classes="guide-search", on_submit=submit):
                with t.label(classes="field"):
                    t.span("何をしたいですか？")
                    t.input(
                        type="search",
                        id="guide-query",
                        classes="form-control",
                        value=query,
                        on_input=update,
                        placeholder="例　APIを使いたい、読み取りだけ許可したい",
                        required=input_rule("guide-query"),
                    )
                with t.label(classes="field"):
                    t.span("業務の種類", id="guide-role-label")
                    with t.select(
                        id="guide-role",
                        aria_labelledby="guide-role-label",
                        classes="form-select",
                        on_change=update,
                        required=input_rule("guide-role"),
                    ):
                        for label in ROLES:
                            t.option(
                                {"利用者": "APIの利用", "提供者": "APIの提供", "管理者": "運営管理"}.get(
                                    label, label
                                ),
                                value=label,
                                selected=label == role,
                            )
                t.button("ガイドを検索", type="submit", classes=button_classes("view"))

    t.p(
        "手順が見つかりませんでした。業務の種類を［すべて］にするか、画面名や別の言葉で検索してください。",
        id="guide-empty",
        hidden=bool(results),
        classes="empty",
    )
    with result_table("操作手順", ("手順", "対象の役割"), body_id="guide-grid"):
        for g in [*results, *(g for g in GUIDES if g not in results)]:
            with t.tr(id="guide-card-" + g.id, hidden=g not in results):
                with t.th(scope="row"):
                    t.a(g.title, href="#/guide/" + g.id, data_list_row="true")
                t.td("・".join(audiences(g)))

    if user := ctx.get("me"):
        screen_index(user, routes)


def screen_index(user: dict[str, Any], routes: dict[str, Any]) -> None:
    """許可された全画面の業務目的、操作の入口、画面例を持つ関連記事を表示する。"""
    with disclosure("画面別の操作先"):
        with t.ul(id="guide-screen-index"):
            for route, screen in sorted(routes.items()):
                if not screen.visible(user):
                    continue
                with t.li(data_guide_route=route):
                    t.p(screen.purpose or screen.description)
                    if screen.menu_paths:
                        for path, label in screen.menu_paths(user):
                            t.a(label, href="#/" + path)
                    elif not route.endswith("/"):
                        t.a("画面を開く", href="#/" + route)
                    elif screen.parent and routes[screen.parent].visible(user):
                        t.a("一覧から対象を選ぶ", href="#/" + screen.parent)
                    for guide in GUIDES:
                        if any(step.example in screen.examples for step in guide.walkthrough):
                            t.a(guide.title, href="#/guide/" + guide.id)


def article(
    key: str,
    user: dict[str, Any],
    pages: dict[str, str],
    go: Callable[..., Awaitable[None]],
    btn: Callable[..., object],
    examples: dict[str, Callable[[], None]],
) -> None:
    """手順・画面例・関連操作を表示する。"""
    g = BY_ID.get(key)
    if not g:
        t.p("指定された手順が見つかりません。")
        return
    t.p("・".join(audiences(g)) + "向け", classes="muted")
    goal, route_steps = QUICK_STARTS[g.role]
    path = tuple(route_steps)
    if key in path:
        position = path.index(key)
        t.p(f"{g.role}のクイックスタート　{position + 1}/{len(path)}　{goal}")

    with t.section(classes="box guide-article"):
        t.p(g.prerequisite)
        with t.ol():
            for number, step in enumerate(g.walkthrough, 1):
                with t.li():
                    t.p(step.instruction)
                    video_button(f"手順{number}から動画を見る", user=user, step=f"{key}-{number}")
                    step_preview(step, number, g.id, examples[step.example])
        t.h2("操作後の確認")
        t.p(g.result)
        with t.p():
            t.a("役割別の操作条件と結果を読む", href=f"/guide-reference/{key}.html")
        for feature in FEATURES.values():
            if feature.article == key:
                with t.section():
                    t.h3(feature.title)
                    t.p("対象：" + feature.role)
                    t.p(feature.procedure)
                    t.p(feature.result)
        allowed = (
            (g.start != "inventory" or user["owners"])
            and (g.start != "inbox" or user["owners"] or user["leads"])
            and (g.start != "members" or user["admin"])
            and (key != "organization" or user["admin"])
            and (key not in ("suspend", "limits") or user["admin"] or user["leads"])
            and (key not in ("notice", "alerts") or user["admin"] or user["owners"])
        )
        if allowed:
            btn("「" + pages[g.start] + "」を開く", go, g.start, intent="view")

    if key in path:
        position = path.index(key)
        if position + 1 < len(path):
            with t.nav(aria_label="クイックスタートの続き"):
                following = path[position + 1]
                t.a("次の手順へ　" + BY_ID[following].title, href="#/guide/" + following)
        else:
            t.p(f"{g.role}のクイックスタートはここまでです。")
    next_steps = {
        "apply": ("status",),
        "status": ("credential", "invoke"),
        "credential": ("invoke", "rotate"),
        "keys": ("invoke",),
        "invoke": ("logs",),
        "publish": ("visibility", "review"),
        "review": ("operations",),
        "member": ("organization",),
        "metrics": ("logs",),
        "logs": ("audit",),
    }
    if key in next_steps:
        with t.section(classes="box"):
            t.h2("関連する手順")
            with t.ul():
                for related in next_steps[key]:
                    with t.li():
                        t.a(BY_ID[related].title, href="#/guide/" + related)
