"""利用できる商品の近道と実行履歴をAPIクライアントに表示する。"""

from content.access_log_display import local_time
from content.portal_labels import LABEL
from puepy import t
from runtime.portal_ui import ctx
from runtime.request_history import records, toggle_pin

from components.catalog import asset_icon
from components.controls import btn
from components.list_layout import result_table
from components.work_tabs import route_tabs


def asset_links(keys: list[str], assets: dict[str, str]) -> None:
    """商品名からAPIクライアントを開く一覧を描画する。"""
    with t.ul(classes="shortcut-list"):
        for key in keys:
            with t.li():
                t.a(assets[key], href="#/console/" + key)


def favorite_control(asset_id: str) -> None:
    """選択中の商品をこの端末のお気に入りに追加・解除する。"""
    saved = any(r.get("asset") == asset_id for r in records("pins"))
    with t.div(classes="favorite-control"):
        btn(
            "お気に入りから外す" if saved else "お気に入りに追加", toggle_pin, asset_id, intent="execute"
        )


def shortcuts() -> None:
    """お気に入りと直近の実行を、現在利用できる商品に絞って表示する。"""
    assets = {r["asset_id"]: r["asset_name"] for r in ctx.get("console_rights", [])}
    favorites = [r["asset"] for r in records("pins") if r.get("asset") in assets]
    recent = list(dict.fromkeys(r["asset"] for r in records("calls") if r.get("asset") in assets))
    if favorites:
        with t.section(classes="box", aria_labelledby="favorite-apis"):
            t.h2("お気に入りのAPI", id="favorite-apis")
            asset_links(favorites, assets)
    with t.section(classes="box", aria_labelledby="recent-apis"):
        with t.div(classes="shortcut-heading"):
            t.h2("最近使ったAPI", id="recent-apis")
            t.a("実行履歴を開く", href="#/console-history")
        if recent:
            asset_links(recent, assets)
        else:
            t.p("実行したAPIがここに表示されます。")


def history_view() -> None:
    """現在も利用できる操作の再開リンクを表示する。"""
    rights = {
        (r["asset_id"], r["environment"], r["project"]): r["asset_name"] for r in ctx["console_rights"]
    }
    entries = [
        r
        for r in records("calls")
        if not r.get("asset") or (r["asset"], r["env"], r["project"]) in rights
    ]
    route_tabs(
        "APIクライアントの表示",
        "console-history",
        (
            ("console", "承認済みAPI"),
            ("console?mode=direct", "URL直接入力"),
            ("console-history", "実行履歴"),
        ),
    )
    if not entries:
        t.p("実行履歴はありません。")
        return
    with t.div(classes="results-head"):
        t.h2("この端末の実行履歴")
        t.span("直近30件", classes="tag-label")
    with result_table(
        "実行履歴",
        ("実行時刻", "商品", "操作", "環境", "結果", "入力"),
        stacked_rows="history-table",
    ):
        for r in entries:
            approved = bool(r.get("asset"))
            with t.tr(role="row"):
                t.th(local_time(r["at"]), scope="row", role="rowheader")
                with t.td(role="cell"):
                    if approved:
                        name = rights[r["asset"], r["env"], r["project"]]
                        with t.div(classes="history-product"):
                            asset_icon(name)
                            with t.div():
                                t.strong(name)
                                t.small(r["project"], classes="muted")
                    else:
                        t.span("URL直接入力")
                with t.td(classes="mono", role="cell"):
                    if approved:
                        t.code(r["operation"])
                    else:
                        t.strong(f"{r['method']} {r['url']}")
                t.td(LABEL.get(r.get("env", ""), r.get("env", "—")), role="cell")
                with t.td(role="cell"):
                    status = r.get("status")
                    if isinstance(status, int) and 100 <= status <= 599:
                        t.span(
                            f"HTTP {status}",
                            classes="status-chip " + ("rejected" if status >= 400 else "approved"),
                        )
                    else:
                        t.span("未確認", classes="status-chip")
                with t.td(role="cell"):
                    t.a("入力画面に戻す", href="#/console?history=" + r["id"])
    t.p("保存を選んだ入力だけを復元します。認証ヘッダーは保存しません。", classes="info-line")
