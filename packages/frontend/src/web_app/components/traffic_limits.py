"""提供者が商品・環境別の共有送信枠を確認して変更する。"""

from __future__ import annotations

from typing import Any

from apis import client
from apis import products as products_api
from content.portal_labels import LABEL
from js import window
from puepy import t
from runtime.portal_ui import ctx, value

from components.controls import btn, field


def limits_form(asset: dict[str, Any]) -> None:
    """編集中の商品にだけ取得済みの送信枠を表示する。"""
    key = asset["id"]

    async def read() -> None:
        ctx["traffic_editor"] = (key, await products_api.traffic_limits(key))

    async def save(env: str, clear: bool = False) -> None:
        data = None
        if clear:
            message = (
                f"「{asset['name']}」の{LABEL[env]}環境の共有送信枠を解除しますか？\n"
                "全プロジェクトでこの枠による制限がなくなります。プロジェクト別の利用上限は変わりません。"
            )
            if not window.confirm(message):
                ctx["keep_form"] = True
                return
        else:
            try:
                data = {"rate": int(value("rate-" + env)), "burst": int(value("burst-" + env))}
            except ValueError as exc:
                raise client.InputError("秒間件数と集中件数は整数で入力してください") from exc
        await products_api.configure_traffic(key, env, data)
        await read()

    with t.section(classes="box"):
        t.h3("環境別の集中呼び出し制御")
        current = ctx.get("traffic_editor")
        if not current or current[0] != key:
            btn("共有送信枠を確認", read, intent="view")
            return
        for env in asset.get("environments", []):
            limit = current[1].get(env, {})
            with t.fieldset():
                t.legend(LABEL[env])
                field(
                    "秒間の持続件数",
                    "rate-" + env,
                    text=str(limit.get("rate", "")),
                    rule="alert-threshold",
                )
                field(
                    "同時に許す件数",
                    "burst-" + env,
                    text=str(limit.get("burst", "")),
                    rule="alert-threshold",
                )
                with t.div(classes="btn-grouping"):
                    btn("送信枠を保存", save, env, intent="execute")
                    if limit:
                        btn("送信枠を解除", save, env, True, intent="danger")
