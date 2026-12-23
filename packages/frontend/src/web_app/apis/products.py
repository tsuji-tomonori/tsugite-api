"""商品の公開・仕様・操作権限のAPIを呼び出す。"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote, urlencode

from apis import client


async def asset(key: str) -> dict[str, Any]:
    """商品詳細を取得する。"""
    return await client.request_object("/apis/" + quote(key, safe=""))


async def catalog(params: dict[str, Any]) -> dict[str, Any]:
    """カタログを検索する。"""
    return await client.request_object("/catalog-page?" + urlencode(params))


async def publication(asset_id: str, published: bool) -> None:
    """商品の公開状態を変更する。"""
    await client.api("/apis/" + asset_id + "/publication?published=" + str(published).lower(), "PUT")


async def operations(asset_id: str, scope: dict[str, str] | None = None) -> dict[str, Any]:
    """商品全体、または承認済み共有利用先の操作権限を取得する。"""
    query = ("?" + urlencode(scope)) if scope else ""
    return await client.request_object("/apis/" + quote(asset_id, safe="") + "/operation-policy" + query)


async def save_operations(asset_id: str, data: dict[str, Any]) -> None:
    """操作権限を保存する。"""
    await client.api("/apis/" + quote(asset_id, safe="") + "/operation-policy", "PUT", data)


async def policy(asset_id: str) -> dict[str, Any]:
    """商品の公開範囲を取得する。"""
    return await client.request_object("/apis/" + asset_id + "/policy")


async def save_policy(asset_id: str, revision: int, data: dict[str, Any]) -> None:
    """商品の公開範囲を保存する。"""
    await client.api("/apis/" + asset_id + "/policy?revision=" + str(revision), "PUT", data)


async def suspend(asset_id: str, suspended: bool, reason: str | None = None) -> None:
    """商品の利用停止状態を保存し、一時停止の場合だけ理由を送る。"""
    path = "/apis/" + asset_id + "/suspension?suspended=" + str(suspended).lower()
    if suspended and reason:
        await client.api(path, "PUT", {"stop_reason": reason})
    else:
        await client.api(path, "PUT")


async def delete_asset(asset_id: str, revision: int) -> None:
    """指定した版の商品を削除する。"""
    await client.api("/apis/" + asset_id + "?revision=" + str(revision), "DELETE")


async def update_asset(asset_id: str, revision: int, data: dict[str, Any]) -> dict[str, Any]:
    """指定した版の商品を更新する。"""
    return await client.request_object("/apis/" + asset_id + "?revision=" + str(revision), "PUT", data)


async def preview_definition(source: str, json_file: bool) -> dict[str, Any]:
    """入力中の定義を検証し、編集用のYAMLを取得する。"""
    return await client.request_object(
        "/definition-preview", "POST", {"source": source, "json_file": json_file}
    )


async def preview_tags(name: str, summary: str, source: str, json_file: bool) -> list[str]:
    """未保存の商品内容に一致するタグを取得する。"""
    result = await client.request_object(
        "/tag-preview",
        "POST",
        {"name": name, "summary": summary, "source": source, "json_file": json_file},
    )
    return list(result["tags"])


async def create_asset(data: dict[str, Any]) -> dict[str, Any]:
    """商品を登録する。"""
    return await client.request_object("/apis", "POST", data)


async def publication_policy() -> dict[str, Any]:
    """提供ガイドラインと承認順を取得する。"""
    return await client.request_object("/publication-policy")


async def save_publication_policy(data: dict[str, Any]) -> None:
    """これから受け付ける公開申請のルールを保存する。"""
    await client.api("/publication-policy", "PUT", data)


async def publication_requests() -> list[dict[str, Any]]:
    """判断可能な公開申請を取得する。"""
    return await client.request_rows("/publication-requests")


async def decide_publication(key: str, data: dict[str, Any]) -> None:
    """商品版を指定して公開申請を審査する。"""
    await client.api("/apis/" + quote(key, safe="") + "/publication-decisions", "POST", data)


async def decide_publication_for_receipt(key: str, data: dict[str, Any]) -> tuple[dict[str, Any], str]:
    """対象の初回公開判断だけ、同じ応答の商品とリクエストIDを返す。"""
    ids: list[str] = []
    result: dict[str, Any] = await client.api(
        "/apis/" + quote(key, safe="") + "/publication-decisions",
        "POST",
        data,
        success_status=200,
        receive_request_id=ids.append,
    )
    return result, next(iter(ids), "")


async def change_preview(key: str, revision: int, data: dict[str, Any]) -> dict[str, Any]:
    """編集中の版に対する保存前の影響を取得する。"""
    return await client.request_object(
        "/apis/" + quote(key, safe="") + "/change-preview?revision=" + str(revision), "POST", data
    )


async def trial_flow(data: dict[str, Any]) -> list[dict[str, Any]]:
    """申請を作成せず、入力中の承認経路を判定する。"""
    result: list[dict[str, Any]] = await client.api("/review-flow-trial", "POST", data)
    return result


async def traffic_limits(asset_id: str) -> dict[str, Any]:
    """提供者の共有送信枠を環境別に取得する。"""
    return await client.request_object("/apis/" + quote(asset_id, safe="") + "/traffic-limits")


async def configure_traffic(asset_id: str, env: str, data: dict[str, int] | None) -> None:
    """環境ごとの送信枠を設定する。"""
    await client.api(
        "/apis/" + quote(asset_id, safe="") + "/traffic-limits/" + quote(env, safe=""), "PUT", data
    )


async def schedule_retirement(key: str, environment: str, data: dict[str, Any]) -> dict[str, Any]:
    """指定した版と環境の提供終了予定を保存する。"""
    return await client.request_object(f"/apis/{key}/version-retirement/{environment}", "PUT", data)
