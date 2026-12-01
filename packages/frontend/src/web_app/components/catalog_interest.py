"""商品の閲覧とチャット検索の集計・明細を表示する。"""

from __future__ import annotations

from apis import activity
from content.access_log_display import local_time
from puepy import t
from runtime.portal_ui import ctx, value

from components.controls import btn, field
from components.list_layout import result_table


async def refresh(
    scope: str = "",
    days: str = "30",
    offset: int = 0,
    asset: str = "",
    name: str = "",
    detail_offset: int = 0,
) -> None:
    """閲覧範囲を再検証して集計を更新する。"""
    ctx.pop("interest_report", None)
    report = await activity.interest(
        {
            "scope": scope,
            "days": days,
            "offset": offset,
            "asset_id": asset,
            "detail_offset": detail_offset,
        }
    )
    ctx["interest_report"] = (report, days, offset, asset, name, detail_offset)


async def load_interest(_page: str) -> None:
    """商品利用状況を初期条件で表示する。"""
    await refresh()


async def apply_filters() -> None:
    """選択した所属と期間の先頭ページを表示する。"""
    await refresh(value("interest-scope"), value("interest-days"))


def interest_view() -> None:
    """登録人数と期間中の活動を商品別に表示する。"""
    if not (state := ctx.get("interest_report")):
        return
    report, days, offset, asset, name, detail_offset = state
    scope = report["scope"]
    with t.section(classes="box"):
        field("集計範囲", "interest-scope", options=list(report["scopes"].items()), text=scope)
        field(
            "集計期間",
            "interest-days",
            options=[("1", "今日（UTC）"), ("7", "直近7日"), ("30", "直近30日"), ("90", "直近90日")],
            text=days,
        )
        btn("条件を適用", apply_filters, intent="view")
        t.p(f"登録ユーザー {report['registered']} 人　アクティブユーザー {report['active']} 人")
        t.p(
            "アクティブユーザーは期間中にポータルを開いた人です。プロジェクトを選ぶと、そのプロジェクトが提供する商品の利用状況を表示します。"
        )
    with t.section(classes="box"):
        t.h2("商品別の利用状況")
        if not report["products"]:
            t.p("この期間の閲覧・検索記録はありません。")
        else:
            with result_table(
                "商品別の利用状況", ("商品", "詳細閲覧回数", "閲覧人数", "チャット検索回数")
            ):
                for product in report["products"]:
                    with t.tr():
                        with t.th(scope="row"):
                            btn(
                                product["name"],
                                refresh,
                                scope,
                                days,
                                offset,
                                product["id"],
                                product["name"],
                                intent="view",
                            )
                        for key in ("views", "visitors", "searches"):
                            t.td(str(product[key]))
        if offset:
            btn("前の商品", refresh, scope, days, offset - 25, intent="view")
        if report["more_products"]:
            btn("次の商品", refresh, scope, days, offset + 25, intent="view")
    if asset:
        with t.section(classes="box"):
            t.h2(name + "の閲覧・検索履歴")
            with result_table(
                "閲覧・検索履歴", ("日時", "利用者", "利用時の所属プロジェクト", "操作", "検索時の質問")
            ):
                for row in report["history"]:
                    with t.tr():
                        t.td(local_time(row["at"]))
                        t.td(row["name"], title=row["subject"])
                        t.td("、".join(row["projects"]) or "所属なし")
                        t.td("詳細閲覧" if row["kind"] == "view" else "チャット検索")
                        t.td(row["question"] or "—")
            if detail_offset:
                btn(
                    "前の履歴",
                    refresh,
                    scope,
                    days,
                    offset,
                    asset,
                    name,
                    detail_offset - 25,
                    intent="view",
                )
            if report["more_history"]:
                btn(
                    "次の履歴",
                    refresh,
                    scope,
                    days,
                    offset,
                    asset,
                    name,
                    detail_offset + 25,
                    intent="view",
                )
