"""全画面に共通するヘッダーとナビゲーションを描画する。"""

from __future__ import annotations

from typing import Any

from components.controls import btn
from components.header_search import header_search
from components.list_return import list_return
from components.page_heading import page_heading
from content.input_rules import input_rule
from js import document, window
from pages.organization.login import login_page
from puepy import Page, t
from routing.portal_navigation import go
from routing.screen_registry import Screen, menu, menu_shortcuts, resolve

from runtime.portal_session import logout
from runtime.portal_ui import action, ctx, role_title, route, value


def theme_changed(event: Any) -> None:
    """選んだ表示モードを保存する。"""
    mode = str(event.target.value)
    window.localStorage.setItem("visual-mode", mode)
    document.documentElement.setAttribute("data-mode", mode)


def dismiss_result_banner(event: Any) -> None:
    """入力中の画面を保ったまま、現在の操作結果だけを閉じる。"""
    ctx.update(message="", error=False)
    event.currentTarget.closest(".notice").remove()


def result_banner() -> None:
    """操作結果と閉じるボタンを共通レイアウトに表示する。"""
    if ctx["message"]:
        with t.div(classes="notice error" if ctx["error"] else "notice"):
            t.span(ctx["message"], role="alert" if ctx["error"] else "status")
            t.button(
                "×",
                type="button",
                classes="notice-close",
                aria_label="メッセージを閉じる",
                on_click=dismiss_result_banner,
            )


def set_navigation(opened: bool) -> None:
    """ナビゲーションの開閉状態を反映する。"""
    ctx["nav_open"] = opened
    workspace = document.getElementById("workspace")
    if workspace:
        workspace.setAttribute("data-nav", "open" if opened else "closed")
        document.getElementById("nav-toggle").setAttribute(
            "aria-expanded", "true" if opened else "false"
        )


def toggle_navigation(event: Any) -> None:
    """ボタン操作でメニューを開閉する。"""
    set_navigation(str(event.currentTarget.getAttribute("aria-expanded")) != "true")


def adapt_navigation(event: Any) -> None:
    """画面幅に合わせてメニューを開閉する。"""
    set_navigation(not event.matches)


async def global_search() -> None:
    """ヘッダーの検索語でカタログを開く。"""
    await go("catalog", query=value("global-query"))


def section_links(entries: list[Screen], active: str, page: str) -> None:
    """選択した目的で利用できる画面を表示する。"""
    for entry in entries:
        selected = (
            entry.path == active
            or entry.menu_paths
            and (page == entry.path or page.startswith(entry.path + "/"))
        )
        t.a(
            entry.menu_label or entry.page_title(),
            href="#/" + entry.path,
            aria_current="page" if selected else "false",
            on_click=action(go, entry.path),
        )


async def toggle_section(path: str, expanded: bool) -> None:
    """目的の先頭画面を開き、狭い画面でも次の操作を選べるようにする。"""
    if expanded:
        ctx["section_open"] = False
        return
    await go(path, show_section=True)


class Portal(Page):
    def populate(self) -> None:
        """ログイン状態に合わせて共通レイアウトを描画する。"""
        user, page = ctx["me"], route()
        screen = resolve(page) if user else None
        title = "画面が見つかりません"
        denied = screen is not None and not screen.visible(user)
        if denied:
            screen = None
            title = "この画面を開く権限がありません"
        elif screen:
            title = screen.page_title()

        def visible_title(path: str) -> str | None:
            parent = resolve(path)
            return parent.page_title() if parent and parent.visible(user) else None

        active = (screen.parent or screen.path) if screen else ""
        if screen and screen.path == "api/":
            origin = str(ctx.get("api_list_origin", "")).partition("?")[0]
            if origin and visible_title(origin):
                active = origin
        nav_open = ctx.get("nav_open", not window.matchMedia("(max-width: 780px)").matches)
        groups = menu(user) if user else {}
        with t.header(classes="mast"):
            with t.div(classes="identity"):
                t.span("", classes="brand-mark", aria_hidden="true")
                t.strong("継手API", classes="brand")
                t.span("APIポータル", classes="product")
            if user:
                header_search(global_search, menu_shortcuts(groups))
            with t.label(classes="mode-control"):
                t.span("表示", classes="mode-label")
                with t.select(
                    aria_label="表示モード", on_change=theme_changed, required=input_rule("theme")
                ):
                    for key, label in (("auto", "端末設定"), ("light", "ライト"), ("dark", "ダーク")):
                        t.option(
                            label,
                            value=key,
                            selected=key == (window.localStorage.getItem("visual-mode") or "auto"),
                        )
            if user:
                with t.button(
                    type="button",
                    classes="bell-button",
                    aria_label=f"通知を開く（未読{ctx['badge']}件、要対応{ctx.get('actionable', 0)}件）",
                    on_click=action(go, "notifications"),
                ):
                    t.span("", classes="bell-icon", aria_hidden="true")
                    t.strong(str(ctx["badge"]) if ctx["badge"] else "", id="unread-count")
                    pending = ctx.get("actionable", 0)
                    t.small(f"要対応{pending}" if pending else "", id="actionable-count")
                t.span(
                    " / ".join(sorted(set(user["owners"] + user["projects"]))) or role_title(),
                    classes="project",
                )
                if visible_title("profile"):
                    with t.details(classes="personal-menu"):
                        with t.summary(aria_label="個人メニュー"):
                            t.span("個人メニュー", classes="personal-menu-label")
                            t.span("個人", classes="personal-menu-short", aria_hidden="true")
                        t.a("自分のプロフィール", href="#/profile")
                btn("ログアウト", logout, intent="execute")
        if not ctx["config"] or not user:
            with t.section(classes="login box"):
                result_banner()
                if ctx["config"]:
                    login_page()
                else:
                    t.p("カタログを読み込み中…")
            return
        current = next(
            (
                label
                for label, entries in groups.items()
                if any(
                    entry.path == active
                    or entry.menu_paths
                    and (page == entry.path or page.startswith(entry.path + "/"))
                    for entry in entries
                )
            ),
            "",
        )
        with t.div(
            classes="console-tools", data_section="open" if ctx.get("section_open") else "closed"
        ):
            with t.button(
                type="button",
                id="nav-toggle",
                classes="menu-button",
                aria_label="ナビゲーション",
                aria_controls="portal-nav",
                aria_expanded="true" if nav_open else "false",
                on_click=toggle_navigation,
            ):
                t.span("", classes="menu-icon", aria_hidden="true")
            with t.div(classes="crumb", aria_label="現在地"):
                t.a("継手API", href="#/home")
                t.span("›", aria_hidden="true")
                if (
                    screen
                    and screen.parent
                    and (parent := resolve(active))
                    and parent.path != screen.path
                    and parent.visible(user)
                ):
                    if screen.path == "api/":
                        t.span(parent.page_title())
                    else:
                        t.a(parent.page_title(), href="#/" + parent.path)
                    t.span("›", aria_hidden="true")
                t.strong(title)
            if current:
                with t.nav(classes="section-links", aria_label="目的別メニュー"):
                    section_links(groups[current], active, page)
            if active != "guide":
                t.a(
                    "使い方ガイド",
                    href="#/guide",
                    classes="guide-shortcut",
                    on_click=action(go, "guide"),
                )
        with t.div(id="workspace", classes="workspace", data_nav="open" if nav_open else "closed"):
            with t.nav(id="portal-nav", classes="rail", aria_label="ポータル"):
                t.strong("継手API", classes="rail-title")
                for label, entries in groups.items():
                    expanded = label == current and bool(ctx.get("section_open"))
                    with t.div(classes="rail-group"):
                        t.a(
                            label,
                            href="#/" + entries[0].path,
                            classes="nav-item active" if label == current else "nav-item",
                            aria_current="location" if label == current else "false",
                            aria_expanded="true" if expanded else "false",
                            on_click=action(toggle_section, entries[0].path, expanded),
                        )
                        if expanded:
                            with t.div(classes="rail-links"):
                                section_links(entries, active, page)
            with t.section(classes="content"):
                if screen:
                    list_return(screen.path, screen.parent, visible_title)
                result_banner()
                if denied:
                    with t.div(role="alert"):
                        page_heading(title)
                    return
                if not screen:
                    page_heading(title)
                    return
                if not screen.own_heading:
                    page_heading(title, screen.description, screen.heading_action)
                screen.view()
