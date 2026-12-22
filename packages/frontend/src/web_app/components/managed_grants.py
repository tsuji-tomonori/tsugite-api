"""提供者と組織リーダーが管理する利用権を表示する。"""

from typing import Any

from actions.requests import decide
from apis import access
from content.input_rules import input_rule
from content.portal_labels import LABEL, REVOKE
from puepy import t
from runtime.portal_ui import ctx

from components.controls import btn, field
from components.list_layout import result_table
from components.managed_grants_pair import comparison_view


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
    with result_table("利用権限の管理", ("API", "環境", "利用プロジェクト", "権限の対象", "操作")):
        for row in rows:
            with t.tr():
                t.th(row["asset_name"], scope="row")
                t.td(LABEL[row["environment"]])
                t.td(row["project_name"])
                t.td("個人 · " + row["holder_name"] if row["subject"] else "プロジェクト全体")
                with t.td():
                    field(REVOKE.reason, "reason-" + row["id"], required=input_rule("decision-reason"))
                    btn(REVOKE.button, decide, row, "revoke", intent="danger")
