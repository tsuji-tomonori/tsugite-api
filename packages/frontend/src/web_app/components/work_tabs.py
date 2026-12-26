"""関連画面の移動と、入力を保ったまま選択肢を切り替えるタブを描画する。"""

from collections.abc import Callable, Sequence
from typing import Any

from content.button_style import button_classes
from js import document
from puepy import t
from runtime.portal_ui import ctx


def route_tabs(
    title: str, active: str, items: Sequence[tuple[str, str]], *, extra: Callable[[], None] | None = None
) -> None:
    """閲覧可能な画面だけをリンクとして並べる。"""
    allowed = (ctx.get("me") or {}).get("allowed_screens", ())
    visible = [(path, label) for path, label in items if path.partition("?")[0] in allowed]
    if len(visible) > 1 or extra:
        with t.nav(classes="work-tabs", aria_label=title):
            for path, label in visible:
                t.a(label, href="#/" + path, aria_current="page" if path == active else "false")
            if extra:
                extra()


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

    with t.div(classes="work-tabs choice-tabs", role="group", aria_label=title):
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


def member_tabs(current: str) -> None:
    """ユーザーと管理者の一覧、属性の設定を共通の順で開く。"""
    route_tabs(
        "利用者・組織の表示",
        current,
        (
            ("members?scope=all", "ユーザー"),
            ("members?scope=admin", "管理者"),
            ("metadata", "属性一覧"),
        ),
    )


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


def task_tabs(current: str) -> None:
    """完了したタスクを含め、申請から対応状況へ直接移動できるようにする。"""
    route_tabs(
        "タスクの表示",
        current,
        (
            ("tasks", "対応待ち"),
            ("mine", "自分の申請"),
            ("tasks?lane=reviews", "判断履歴"),
            ("tasks?lane=completed", "完了"),
            ("inquiries", "問い合わせ"),
            ("provider-inquiries", "提供元への問い合わせ"),
        ),
    )


def audit_tabs(current: str) -> None:
    """閲覧できる監査記録の種類を切り替える。"""
    route_tabs(
        "監査履歴の表示",
        current,
        (
            ("audit-logs", "アクセスログ"),
            ("audit", "業務操作履歴"),
        ),
    )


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
