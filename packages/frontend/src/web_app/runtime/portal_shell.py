"""全画面に共通するヘッダーとナビゲーションを描画する。"""

from __future__ import annotations

from functools import partial
from typing import Any

from components.controls import btn
from components.guide_preview import sync_preview_links
from components.guide_video import player, video_dialog
from components.header_search import header_search
from components.list_return import list_return
from components.page_heading import page_heading
from components.portal_menu import open_section_link, shortcuts
from components.work_tabs import section_tabs
from content.input_rules import input_rule
from js import document, window
from pages.organization.login import login_page
from puepy import Page, t
from routing.portal_navigation import go
from routing.screen_registry import menu, menu_shortcuts, resolve, visible_title

from runtime.portal_session import logout
from runtime.portal_ui import action, ctx, role_title, route, value


def theme_changed(event: Any) -> None:
    """選んだ表示モードを保存する。"""
    mode = str(event.target.value)
    window.localStorage.setItem("visual-mode", mode)
    document.documentElement.setAttribute("data-mode", mode)
    sync_preview_links(document, mode)


def dismiss_result_banner(event: Any) -> None:
    """入力中の画面を保ったまま、現在の操作結果だけを閉じる。"""
    ctx.update(message="", error=False)
    notice = event.currentTarget.closest(".notice")
    if document.activeElement == event.currentTarget:
        heading = document.querySelector(".content h1, .login h1")
        if heading:
            heading.setAttribute("tabindex", "-1")
            heading.focus({"preventScroll": True})
    notice.remove()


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


def close_navigation_on_escape(event: Any) -> None:
    """メニューからEscapeで抜けて開閉ボタンへ戻る。"""
    if event.key != "Escape" or event.isComposing or event.defaultPrevented:
        return
    if getattr(event.currentTarget, "tagName", "") == "DETAILS":
        if event.currentTarget.open:
            event.preventDefault()
            event.currentTarget.open = False
            event.currentTarget.querySelector("summary").focus()
        return
    toggle = document.getElementById("nav-toggle")
    if toggle and toggle.getAttribute("aria-expanded") == "true":
        event.preventDefault()
        set_navigation(False)
        toggle.focus({"preventScroll": True})


def remember_menu(event: Any) -> None:
    """分類を開いている間は、画面が変わっても同じ一覧から選べるようにする。"""
    if event.currentTarget.isConnected:
        ctx["all_menu"] = bool(event.currentTarget.open)


def adapt_navigation(event: Any) -> None:
    """画面幅に合わせてメニューを開閉する。"""
    set_navigation(not event.matches)


async def global_search() -> None:
    """ヘッダーの検索語でカタログを開く。"""
    await go("catalog", query=value("global-query"))


async def toggle_section(path: str, expanded: bool) -> None:
    """目的の先頭画面を開き、狭い画面でも次の操作を選べるようにする。"""
    if expanded:
        ctx["section_open"] = False
        return
    await go(path, show_section=True)


def current_location(
    title: str, parent_title: str | None, parent_path: str, nav_open: bool, home: str | None
) -> None:
    """ヘッダーに開閉ボタンと、業務メニューを重ねない現在地を表示する。"""
    with t.div(classes="console-tools"):
        with t.button(
            type="button",
            id="nav-toggle",
            classes="menu-button",
            aria_label="ナビゲーション",
            aria_controls="portal-nav",
            aria_expanded="true" if nav_open else "false",
            on_click=toggle_navigation,
            on_keydown=close_navigation_on_escape,
        ):
            t.span("", classes="menu-icon", aria_hidden="true")
        with t.div(classes="crumb", aria_label="現在地"):
            if home:
                t.a(home, href="#/home")
                t.span("›", aria_hidden="true")
            if parent_title:
                t.a(parent_title, href="#/" + parent_path)
                t.span("›", aria_hidden="true")
            t.strong(title, aria_current="page")


class Portal(Page):
    def populate(self) -> None:
        """ログイン状態に合わせて共通レイアウトを描画する。"""
        player.close()
        user, page = ctx["me"], route()
        screen = resolve(page) if user else None
        title = "画面が見つかりません"
        denied = screen is not None and not screen.visible(user)
        if denied:
            screen = None
            title = "この画面を開く権限がありません"
        elif screen:
            title = screen.page_title()

        destination = partial(visible_title, user)
        active = (screen.parent or screen.path) if screen else ""
        parent_path = active
        if screen and screen.path == "api/":
            origin = str(ctx.get("api_list_origin", ""))
            path = origin.partition("?")[0]
            if path and destination(path):
                active = path
                parent_path = origin
        nav_open = ctx.get("nav_open", not window.matchMedia("(max-width: 780px)").matches)
        groups = menu(user) if user else {}
        with t.header(classes="mast mast-portal" if user else "mast"):
            with t.div(classes="identity"):
                t.span("", classes="brand-mark", aria_hidden="true")
                t.strong("継手API", classes="brand")
                if not user:
                    t.span("APIポータル", classes="product")
            if user:
                parent = resolve(active) if screen and screen.parent else None
                parent_title = (
                    parent.page_title()
                    if screen and parent and parent.path != screen.path and parent.visible(user)
                    else None
                )
                current_location(
                    title,
                    parent_title,
                    parent_path,
                    nav_open,
                    None if screen and screen.path == "home" else destination("home"),
                )
            if user and destination("catalog"):
                header_search(global_search, menu_shortcuts(groups))
            with t.label(classes="mode-control"):
                t.span(classes="mode-label", data_icon="moon", aria_hidden="true")
                with t.select(
                    aria_label="表示モード",
                    title="表示モード",
                    on_change=theme_changed,
                    required=input_rule("theme"),
                ):
                    for key, label in (("auto", "端末設定"), ("light", "ライト"), ("dark", "ダーク")):
                        t.option(
                            label,
                            value=key,
                            selected=key == (window.localStorage.getItem("visual-mode") or "auto"),
                        )
            if user and destination("notifications"):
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
            if user:
                membership = " / ".join(sorted(set(user["owners"] + user["projects"])))
                subject, display = ctx.get("header_name", (None, ""))
                role = role_title()
                if role == "利用者":
                    if user.get("leads"):
                        role = "リーダー"
                    elif user.get("targets"):
                        role = "提供者"
                name = (
                    (display if subject and subject == user.get("subject") else "")
                    or user.get("display_name")
                    or user.get("full_name")
                    or user.get("username")
                    or membership
                    or role
                )
                if profile := destination("profile"):
                    with t.details(classes="personal-menu", on_keydown=close_navigation_on_escape):
                        with t.summary(aria_label="個人メニュー"):
                            t.span(name[:1].upper(), classes="avatar", aria_hidden="true")
                            with t.span(classes="account", title=name):
                                t.strong(name)
                                if name != role:
                                    t.small(role)
                        if membership:
                            t.span(membership, classes="membership")
                        t.a(profile, href="#/profile")
                        btn("ログアウト", logout, intent="execute")
                else:
                    t.span(membership or role_title(), classes="project")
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
                if any(entry.active_in_menu(active, page) for entry in entries)
            ),
            "",
        )
        if destination("guide"):
            video_dialog()
        with t.div(id="workspace", classes="workspace", data_nav="open" if nav_open else "closed"):
            with t.nav(
                id="portal-nav",
                classes="rail",
                aria_label="ポータル",
                on_keydown=close_navigation_on_escape,
            ):
                shortcuts(user, active, current, screen.path if screen else "")
                with t.details(
                    classes="rail-directory", open=ctx.get("all_menu", False), on_toggle=remember_menu
                ):
                    t.summary("すべてのメニュー")
                    for label, entries in groups.items():
                        expanded = label == current and ctx.get("section_open", True)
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
                                    for entry in entries:
                                        selected = entry.active_in_menu(active, page)
                                        t.a(
                                            entry.menu_label or entry.page_title(),
                                            href="#/" + entry.path,
                                            aria_current="page" if selected else "false",
                                            on_click=action(open_section_link, entry.path),
                                        )
            with t.section(classes="content", data_screen=screen.path if screen else ""):
                if not screen:
                    result_banner()
                if denied:
                    with t.div(role="alert"):
                        page_heading(title)
                    return
                if not screen:
                    page_heading(title)
                    return
                if screen.path not in ("notifications/create", "console-history"):
                    list_return(screen.path, screen.parent, destination)
                heading = screen.heading() if screen.heading else title
                page_heading(heading, screen.description, screen.heading_action)
                section_tabs(screen.path, screen.parent)
                result_banner()
                screen.view()
