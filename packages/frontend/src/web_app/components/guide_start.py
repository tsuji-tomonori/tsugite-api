"""役割別の手順を選び、操作例と本人が使える画面への入口を並べる。"""

from collections.abc import Callable
from typing import Any

from content.button_style import button_classes
from content.guide_content import BY_ID, QUICK_STARTS
from puepy import t

from components.catalog import search_fields
from components.guide_preview import example_controls
from components.guide_video import video_button
from components.work_tabs import panel_switch, panel_tabs

TOPICS = {
    "apply": ("在庫を扱うAPIを探す", "商品検索とタグの選択", "book"),
    "status": ("申請状況を確認する", "承認経路と判断理由", "clipboard"),
    "invoke": ("APIを呼び出す", "API仕様と実行結果", "code"),
    "publish": ("APIを登録する", "下書きと公開申請", "box"),
    "review": ("届いた申請を確認する", "利用目的と承認・却下", "clipboard"),
    "member": ("利用者を招待する", "招待先と所属プロジェクト", "team"),
    "organization": ("部署を作成する", "メンバーとリーダーの割り当て", "team"),
}


def quick_start(user: dict[str, Any], routes: dict[str, Any]) -> None:
    """操作を学べる役割と、実際に移動できる画面の権限を分ける。"""
    examples = {key: draw for screen in routes.values() for key, draw in screen.examples.items()}
    roles = [(f"guide-role-{i}", role) for i, role in enumerate(QUICK_STARTS)]
    with t.section(classes="guide-start", aria_label="役割別クイックスタート"):
        panel_tabs("ガイドの役割", roles)
        for section, role in roles:
            _, path = QUICK_STARTS[role]
            panels = [("lesson-" + key, key) for key in path]
            with t.div(id=section, classes="lesson-layout", hidden=section != roles[0][0]):
                topic_list(role, panels)
                for panel, key in panels:
                    guide = BY_ID[key]
                    screen = routes[guide.start]
                    with t.article(
                        id=panel,
                        classes="work-panel lesson",
                        hidden=panel != panels[0][0],
                        aria_labelledby=panel + "-button",
                    ):
                        lesson(key, path[key], examples, screen if screen.visible(user) else None, user)


def topic_list(role: str, panels: list[tuple[str, str]]) -> None:
    """選択中の項目と手順の表示を同期する。"""
    choose = panel_switch(panels)
    with t.div(classes="lesson-topics"):
        with t.div(classes="lesson-count"):
            t.h2(role + "向けガイド")
            t.span(f"{len(panels)} 件")
        for panel, key in panels:
            title, subtitle, icon = TOPICS[key]
            with t.button(
                type="button",
                classes=button_classes("view"),
                id=panel + "-button",
                value=panel,
                aria_controls=panel,
                aria_pressed=str(panel == panels[0][0]).lower(),
                on_click=choose,
            ):
                t.span(classes="product-symbol", data_icon=icon, aria_hidden="true")
                with t.span():
                    t.strong(title)
                    t.span(subtitle)
                t.span("›", aria_hidden="true")


def inventory_filter() -> None:
    """カタログでタグを選ぶ直前の状態を架空の検索語で示す。"""
    with t.div(classes="catalog-keyword"):
        search_fields(
            {"query": "在庫", "env": "", "tag": "", "available_tags": ["在庫管理"]},
            comparison=True,
        )


def lesson(
    key: str,
    instruction: str,
    examples: dict[str, Callable[[], None]],
    screen: Any,
    user: dict[str, Any],
) -> None:
    """詳細記事と同じ操作例から、最初の操作と次の一手を示す。"""
    guide = BY_ID[key]
    title, _, icon = TOPICS[key]
    step = guide.walkthrough[0]
    t.h3(title, data_icon=icon)
    with t.ol():
        with t.li():
            t.p(
                "APIカタログで「在庫」と入力します。タグが見えないときは「詳細な検索条件」を開きます。"
                if key == "apply"
                else step.instruction
            )
            with t.figure():
                t.figcaption("画面例")
                if key == "apply":
                    example_controls(
                        ("#filter-tag",),
                        "lesson-apply-",
                        inventory_filter,
                        context=("#search", "#filter-env"),
                    )
                else:
                    example_controls(step.targets, "lesson-" + key + "-", examples[step.example])
        t.li(
            "タグで「在庫管理」を選んで検索すると、キーワードとタグの両方に合う商品が残ります。"
            if key == "apply"
            else instruction
        )
    with t.div(classes="lesson-actions"):
        t.a(guide.title, href="#/guide/" + key)
        video_button("動画で手順を見る", user=user, step=key + "-1")
        if screen:
            label = "カタログ" if key == "apply" else screen.page_title()
            t.a(label + "を開く", href="#/" + guide.start, classes=button_classes("view"))
