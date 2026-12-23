"""商品の停止・公開範囲・削除を扱う。"""

from __future__ import annotations

from typing import Any

from apis import products as products_api
from js import document, window
from routing.portal_navigation import go, load
from runtime.portal_ui import ctx, value

from actions.stop_reason import entered_stop_reason


async def apply_suspension(asset: dict[str, Any], suspended: bool, reason: str | None) -> None:
    """確認した同じ商品版の状態と、確定時だけの理由を送る。"""
    await products_api.suspend(asset["id"], suspended, reason)
    ctx.pop("stop_reason_result", None)
    await load()
    verb = "一時停止" if suspended else "再開"
    ctx["message"] = "APIへのアクセスを" + verb + "しました"


async def stop_confirmed_api(asset: dict[str, Any]) -> None:
    """画面内の確認で入力した理由を、既存の停止処理で保存する。"""
    await apply_suspension(asset, True, entered_stop_reason())


async def change_suspension(asset: dict[str, Any]) -> None:
    """商品の利用停止状態を切り替える。"""
    suspended = not asset["suspended"]
    action = "一時停止" if suspended else "再開"
    reason = entered_stop_reason() if suspended else None
    if window.confirm(
        asset["name"]
        + "への全環境のアクセスを"
        + action
        + "しますか？\n既存の利用権は保持され、設定を再変更できます。"
    ):
        await apply_suspension(asset, suspended, reason)
    else:
        ctx["keep_form"] = True


async def save_policy(asset: dict[str, Any]) -> None:
    """公開範囲を版番号付きで保存する。"""
    data: dict[str, Any] = {"visibility": value("policy-visibility")}
    for key in ("projects", "departments", "auto_departments", "delegates", "metadata_values"):
        fields = document.querySelectorAll('input[name="policy-' + key + '"]:checked')
        data[key] = [str(fields.item(i).value) for i in range(fields.length)]
    data["auto_titles"] = [
        v.strip() for v in value("policy-titles").replace("、", ",").split(",") if v.strip()
    ]
    await products_api.save_policy(asset["id"], asset["revision"], data)
    await load()
    ctx["message"] = "公開範囲と承認ルールを保存しました"


async def delete_listing(asset: dict[str, Any]) -> None:
    """確認済みの商品を削除する。"""
    version = (asset.get("spec") or {}).get("info", {}).get("version")
    target = f"削除するAPI：{asset['name']}（ID：{asset['id']}）"
    if version:
        target += f"\nAPI仕様の版：{version}"
    if window.confirm(
        target
        + "\nこのAPIの既存の利用権と審査中の利用申請を終了します。監査記録は保持します。"
        + "\n削除しますか？ この画面から商品と利用権を元に戻すことはできません。"
    ):
        await products_api.delete_asset(asset["id"], asset["revision"])
        await go("inventory")
        ctx["message"] = "APIを削除しました"
