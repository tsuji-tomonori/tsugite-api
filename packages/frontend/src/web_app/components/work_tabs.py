"""関連画面の移動と、入力を保ったまま選択肢を切り替えるタブを描画する。"""

from collections.abc import Callable, Sequence
from typing import Any

from actions.dashboard_projects import current_project_dashboard
from actions.logs import detail_path
from content.asset_pages import asset_pages
from content.button_style import button_classes
from js import document
from puepy import t
from routing.workspace_path import member_list_path
from runtime.portal_ui import ctx, route_params

TASK_TABS = (
    ("tasks", "対応待ち"),
    ("mine", "自分の申請"),
    ("tasks?lane=reviews", "判断履歴"),
    ("tasks?lane=completed", "完了"),
    ("inquiries", "問い合わせ"),
    ("provider-inquiries", "提供元への問い合わせ"),
)
MEMBER_TABS = (
    (member_list_path(False), "ユーザー"),
    (member_list_path(True), "管理者"),
    ("metadata", "属性一覧"),
)
NOTICE_TABS = (("notifications", "受信した通知"), ("notifications/create", "利用者に通知を送る"))
CONSOLE_TABS = (
    ("console", "承認済みAPI"),
    ("console?mode=direct", "URL直接入力"),
    ("console-history", "実行履歴"),
)


def route_tabs(title: str, active: str, items: Sequence[tuple[str, str]]) -> None:
    """閲覧できる移動先を同じ順番で並べ、現在のページを示す。"""
    allowed = (ctx.get("me") or {}).get("allowed_screens", ())
    visible = [(path, label) for path, label in items if path.partition("?")[0] in allowed]
    if len(visible) > 1:
        page_links(title, active, visible)


def page_links(title: str, active: str, items: Sequence[tuple[str, str]]) -> None:
    """一覧や詳細から利用できるページを通常のリンクで開く。"""
    with t.nav(classes="work-tabs", aria_label=title):
        for path, label in items:
            t.a(label, href="#/" + path, aria_current="page" if path == active else "false")


def console_tabs() -> None:
    """入力方式の切り替えでは下書きを残し、実行履歴だけ別画面に移る。"""
    modes = ("approved", "direct")

    def choose(event: Any) -> None:
        selected = str(event.currentTarget.value)
        ctx["console_mode"] = selected
        for key in modes:
            document.getElementById("console-mode-" + key).ariaPressed = str(key == selected).lower()
            document.getElementById("console-panel-" + key).hidden = key != selected

    with t.nav(classes="work-tabs", aria_label="APIクライアントの表示"):
        for key, (_, label) in zip(modes, CONSOLE_TABS[:2], strict=True):
            t.button(
                label,
                id="console-mode-" + key,
                type="button",
                value=key,
                aria_pressed=str(key == ctx.get("console_mode", "approved")).lower(),
                aria_controls="console-panel-" + key,
                classes=button_classes("view"),
                on_click=choose,
            )
        path, label = CONSOLE_TABS[-1]
        if path in (ctx.get("me") or {}).get("allowed_screens", ()):
            t.a(label, href="#/" + path)


def dashboard_sections() -> None:
    """選択中の所属や期間を変えずに、同じ画面の各集計へ移る。"""
    state = current_project_dashboard()
    enabled = state is None or bool(state.project)
    sections = (
        ("usage-day", "直近24時間"),
        ("usage-chart", "メトリクス"),
        ("usage-recent", "最近の呼び出し"),
    )

    def jump(event: Any) -> None:
        destination = str(event.currentTarget.value)
        for key, _label in sections:
            document.getElementById(key + "-button").ariaPressed = str(key == destination).lower()
        target = document.getElementById(destination)
        target.focus()
        target.scrollIntoView()

    with t.nav(classes="work-tabs", aria_label="利用状況の表示"):
        for key, label in sections:
            t.button(
                label,
                id=key + "-button",
                value=key,
                type="button",
                classes=button_classes("view"),
                aria_pressed=str(enabled and key == "usage-day").lower(),
                disabled=not enabled,
                on_click=jump,
            )


def personal_log_tabs(key: str, unit: str, current: str) -> None:
    """リクエストIDと所属を保ち、記録・問い合わせ・チャットを切り替える。"""
    views = (("", "リクエスト"), ("inquiry", "問い合わせ"), ("chat", "チャット"))
    page_links(
        "アクセスログ詳細の表示",
        detail_path(key, unit, current),
        [(detail_path(key, unit, view), label) for view, label in views],
    )


def asset_tabs(asset: dict[str, Any]) -> None:
    """同じ商品の各ページに直接移動できるリンクを表示する。"""
    selected, pages = asset_pages(asset, ctx["me"], route_params().get("view", ""))
    base = "api/" + asset["id"]
    paths = {key: base if key == "operations" else base + "?view=" + key for key in pages}
    if len(paths) > 1:
        page_links("商品の情報", paths[selected], [(paths[key], label) for key, label in pages.items()])


def section_tabs(path: str, parent: str) -> None:
    """各画面の取得結果にかかわらず、詳細でも親と同じ移動先を見出しの下に置く。"""
    current = parent or path
    if current in ("tasks", "mine", "inquiries", "provider-inquiries"):
        if current == "tasks":
            lane = route_params().get("lane")
            if path == "tasks/":
                current = (ctx.get("board") or {}).get("list_hash", "#/tasks").removeprefix("#/")
                if current not in dict(TASK_TABS):
                    current = "tasks"
            elif lane in ("completed", "reviews"):
                current = "tasks?lane=" + lane
        route_tabs("タスクの表示", current, TASK_TABS)
    elif current in ("members", "metadata", "attributes/"):
        selected = member_list_path(bool(ctx.get("member_admins")))
        route_tabs("利用者・組織の表示", selected if current == "members" else "metadata", MEMBER_TABS)
    elif current in ("audit-logs", "audit"):
        route_tabs(
            "監査履歴の表示", current, (("audit-logs", "アクセスログ"), ("audit", "業務操作履歴"))
        )
    elif current in ("departments", "projects"):
        route_tabs("組織の表示", current, (("departments", "部署"), ("projects", "プロジェクト")))
    elif current == "notifications":
        me = ctx.get("me") or {}
        if me.get("admin") or me.get("owners") and ctx.get("targets"):
            route_tabs("通知の表示", path, NOTICE_TABS)
    elif path == "dashboard":
        dashboard_sections()
    elif path == "console-history":
        route_tabs("APIクライアントの表示", path, CONSOLE_TABS)
    elif current == "console":
        console_tabs()
    elif path == "api/" and (asset := ctx.get("detail")):
        asset_tabs(asset)
    elif path == "logs/" and (detail := ctx.get("log_detail")):
        _, row, unit, view = detail
        personal_log_tabs(row["request_id"], unit, view)


def choice_tabs(
    identifier: str,
    title: str,
    choices: Sequence[tuple[str, str]],
    selected: str,
    change: Callable[[Any], None],
    *,
    disabled: bool = False,
) -> Callable[[Any], None]:
    """選択値は小画面用の選択欄と共有し、操作時は対応する処理を一度だけ呼ぶ。"""

    def choose(event: Any) -> None:
        value = str(event.target.value)
        document.getElementById(identifier).value = value
        for key, _ in choices:
            document.getElementById(identifier + "-tab-" + key).ariaPressed = str(key == value).lower()
        change(event)

    with t.div(
        classes="work-tabs choice-tabs", role="group", aria_label=title, data_choice_for=identifier
    ):
        for key, label in choices:
            t.button(
                label,
                type="button",
                id=identifier + "-tab-" + key,
                value=key,
                classes=button_classes("view"),
                aria_pressed=str(key == selected).lower(),
                disabled=disabled,
                on_click=choose,
            )
    return choose


def destination_list(
    title: str,
    field_id: str,
    items: Sequence[tuple[str, str, str]],
    selected: str,
    *,
    on_select: Callable[[str], None] | None = None,
) -> Callable[[Any], None]:
    """招待先や配信先の一覧と入力フォームの選択を同期する。"""
    prefix = field_id + "-choice-"

    def choose(event: Any) -> None:
        key = str(event.currentTarget.value)
        document.getElementById(field_id).value = key
        for index, (value, _, _) in enumerate(items):
            document.getElementById(prefix + str(index)).ariaPressed = str(key == value).lower()
        if on_select:
            on_select(key)

    with t.section(classes="work-panel destinations"):
        with t.h2():
            t.span(title)
            t.small(f"{len(items)} 件")
        with t.div(classes="destination-list"):
            for index, (value, name, detail) in enumerate(items):
                with t.button(
                    type="button",
                    value=value,
                    id=prefix + str(index),
                    classes=button_classes("view"),
                    data_icon="bell" if value == "*" else "team",
                    aria_pressed=str(value == selected).lower(),
                    on_click=choose,
                ):
                    with t.span():
                        t.strong(name)
                        if detail:
                            t.small(detail)
    return choose


def panel_switch(panels: Sequence[tuple[str, str]]) -> Callable[[Any], None]:
    """選択したタブまたは項目と、対応するパネルの表示を同期する。"""

    def choose(event: Any) -> None:
        current = str(event.currentTarget.value)
        for key, _label in panels:
            document.getElementById(key).hidden = key != current
            document.getElementById(key + "-button").ariaPressed = str(key == current).lower()

    return choose


def panel_tabs(title: str, panels: Sequence[tuple[str, str]]) -> None:
    """同一画面の入力を破棄せず、一つの内容を選んで表示する。"""

    choose = panel_switch(panels)
    with t.div(classes="work-tabs", role="group", aria_label=title):
        for key, label in panels:
            t.button(
                label,
                type="button",
                classes=button_classes("view"),
                id=key + "-button",
                value=key,
                aria_controls=key,
                aria_pressed=str(key == panels[0][0]).lower(),
                on_click=choose,
            )
