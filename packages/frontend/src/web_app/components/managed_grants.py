"""提供者と組織リーダーが管理する利用権を表示する。"""

from typing import Any

from actions.requests import decide
from apis import access
from content.button_style import button_classes
from content.input_rules import input_rule
from content.portal_labels import LABEL, REVOKE
from puepy import t
from runtime.portal_ui import ctx

from components.controls import btn, field
from components.managed_grants_pair import comparison_view
from components.work_tabs import panel_switch


async def load_grants(page: str) -> None:
    """現在の所属で取り消せる承認済み利用権を取得する。"""
    ctx["managed_grants"] = await access.managed_grants()


def grants_view() -> None:
    """個人用とプロジェクト用の利用権を区別して表示する。"""
    rows: list[dict[str, Any]] = ctx.get("managed_grants", [])
    if comparison_view(rows):
        return
    if not rows:
        t.p("取り消せる利用権限はありません。")
        return
    panels = [(f"grant-{i}", row["asset_name"]) for i, row in enumerate(rows)]
    select = panel_switch(panels)
    with t.div(classes="work-pair grant-manager"):
        with t.section(classes="work-panel grant-directory"):
            with t.h2():
                t.span("利用中の権限")
                t.small(f"{len(rows)} 件")
            with t.table(aria_label="利用権限の管理", role="table"):
                with t.thead(), t.tr():
                    for label in ("API", "環境", "利用プロジェクト", "権限の対象"):
                        t.th(label, scope="col")
                with t.tbody(role="rowgroup"):
                    for index, (panel, title) in enumerate(panels):
                        row = rows[index]
                        with t.tr(role="row"):
                            with t.th(scope="row", role="rowheader"):
                                t.button(
                                    title,
                                    type="button",
                                    classes=button_classes("view"),
                                    id=panel + "-button",
                                    value=panel,
                                    aria_controls=panel,
                                    aria_pressed=str(index == 0).lower(),
                                    aria_describedby=f"{panel}-project {panel}-env {panel}-holder",
                                    on_click=select,
                                )
                            t.td(LABEL[row["environment"]], role="cell", id=panel + "-env")
                            t.td(row["project_name"], role="cell", id=panel + "-project")
                            t.td(holder(row), role="cell", id=panel + "-holder")
        for index, (panel, title) in enumerate(panels):
            row = rows[index]
            with t.section(
                classes="work-panel box grant-info",
                id=panel,
                hidden=index != 0,
                aria_labelledby=panel + "-button",
            ):
                t.h2(title, data_icon="box")
                with t.dl(classes="work-fields"):
                    t.dt("利用プロジェクト")
                    t.dd(row["project_name"])
                    t.dt("環境")
                    t.dd(LABEL[row["environment"]])
                    t.dt("権限の対象")
                    t.dd(holder(row))
                field(REVOKE.reason, "reason-" + row["id"], required=input_rule("decision-reason"))
                t.p("取り消す前に、対象と理由をもう一度確認できます。", classes="info-line")
                with t.div(classes="btn-grouping"):
                    btn(REVOKE.button, decide, row, "revoke", intent="danger")


def holder(row: dict[str, Any]) -> str:
    """利用権を持つ個人とプロジェクト全体を区別する。"""
    return "個人 · " + row["holder_name"] if row["subject"] else "プロジェクト全体"
