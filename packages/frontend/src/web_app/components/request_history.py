"""利用できる商品の近道と実行履歴をAPIクライアントに表示する。"""

from content.access_log_display import local_time
from content.portal_labels import LABEL
from puepy import t
from runtime.portal_ui import ctx
from runtime.request_history import records, toggle_pin

from components.controls import btn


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
    if not entries:
        t.p("実行履歴はありません。")
    for r in entries:
        if r.get("asset"):
            name = rights[r["asset"], r["env"], r["project"]]
            label = f"{name} · {r['operation']} · {LABEL.get(r['env'], r['env'])} · {r['project']}"
        else:
            label = f"{r['method']} {r['url']}"
        with t.div(classes="box"):
            t.strong(label)
            t.p(f"{local_time(r['at'])} · HTTP {r['status']}")
            t.a("入力画面に戻す", href="#/console?history=" + r["id"])
