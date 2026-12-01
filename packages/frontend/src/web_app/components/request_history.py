"""利用できる商品の近道と実行履歴をAPIクライアントに表示する。"""

from content.access_log_display import local_time
from content.portal_labels import LABEL
from puepy import t
from runtime.portal_ui import ctx
from runtime.request_history import records, toggle_pin

from components.controls import btn


def shortcuts() -> None:
    """固定した商品と最近実行した商品を利用権に照合して表示する。"""
    assets = {r["asset_id"]: r["asset_name"] for r in ctx.get("console_rights", [])}
    pins = [r.get("asset") for r in records("pins")]
    recent = list(dict.fromkeys(r.get("asset") for r in records("calls")))
    with t.section(classes="box"):
        t.h2("最近使ったAPI")
        for key in dict.fromkeys([*pins, *recent]):
            if key and key in assets:
                with t.div(classes="btn-grouping"):
                    t.a(assets[key], href="#/console/" + key)
                    btn("固定を外す" if key in pins else "固定する", toggle_pin, key, intent="execute")
        if not any(key in assets for key in [*pins, *recent]):
            t.p("実行したAPIがここに表示されます。")
        t.a("実行履歴を開く", href="#/console-history")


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
