"""掲載商品の登録と編集を扱う。"""

from __future__ import annotations

import json
import re
from typing import Any

from apis import client
from apis import organization as organization_api
from apis import products as products_api
from components import product_views
from js import document, window
from routing.portal_navigation import go
from runtime.portal_ui import ctx, route, value

from actions.listing_data import publication


async def register(publish_now: bool = False) -> None:
    """フォームの入力を商品として保存する。"""
    editing = route().startswith("edit/")
    slug = ctx["detail"].get("slug") if editing else None
    if not slug:
        slug = value("api-slug").strip()
    if not editing and not slug:
        raise client.FieldError({"api-slug": "API識別名を入力してください"})
    if not editing and (len(slug) > 63 or not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", slug)):
        raise client.FieldError(
            {
                "api-slug": "API識別名は63文字以内で、先頭を半角英小文字にし、英小文字・数字・単語間のハイフンで入力してください。"
            }
        )
    chosen = {env: value(env) for env in product_views.ENV if value(env)}
    if not chosen:
        raise client.FieldError({"sandbox": "接続先を一つ以上選んでください"})
    owners = ctx["me"].get("owners", [])
    owner = owners[0] if len(owners) == 1 else ""
    if editing:
        owner = ctx["detail"].get("owner") or owner
    elif len(owners) > 1:
        owner = value("listing-owner")
        if not owner:
            raise client.FieldError({"listing-owner": "提供プロジェクトを選んでください"})
    for env, target in chosen.items():
        if target == product_views.PUBLIC_URL:
            url = value("url-" + env).strip()
            if not url.startswith("https://") or len(url) <= 8:
                raise client.FieldError(
                    {"url-" + env: "https:// で始まる公開ベースURLを入力してください"}
                )
            chosen[env] = url
        else:
            assigned = ctx["me"]["targets"][target]["owner"]
            if owner and owner != assigned:
                raise client.FieldError({env: "同じ提供プロジェクトの接続先を指定してください"})
            owner = assigned
    if not owner:
        raise client.FieldError({"listing-owner": "提供プロジェクトを選んでください"})
    spec_text = value("spec")
    files = document.getElementById("spec-file").files
    if files.length:
        file = files.item(0)
        if file.size > 500000:
            raise client.FieldError({"spec-file": "500KB以内のファイルを選んでください"})
        spec_text = str(await file.text())
    try:
        spec = json.loads(spec_text)
        info = spec["info"]
        if not isinstance(info, dict):
            raise TypeError("OpenAPIのinfoにオブジェクトを指定してください")
    except (ValueError, TypeError, KeyError) as exc:
        raise client.FieldError(
            {
                "spec-file"
                if files.length
                else "spec": "OpenAPI 3.0 / 3.1 のJSONファイルを指定してください"
            }
        ) from exc
    selected = {env: product_views.read_offer(env, value) for env in chosen}
    data = {
        "tags": [
            tag.strip()
            for tag in value("catalog-tags").replace("、", ",").replace("，", ",").split(",")
            if tag.strip()
        ],
        "release_note": value("release-note"),
        "offers": selected,
        "base_path": value("base-path"),
        "name": value("name") or info.get("title", ""),
        "slug": slug or None,
        "summary": value("summary") or info.get("description") or info.get("title", ""),
        "owner": owner,
        "targets": chosen,
        "spec": spec,
    }
    if responsible := value("responsible"):
        data["responsible"] = responsible
    elif editing:
        data["responsible"] = None
    if editing:
        row = ctx["detail"]
        if "spec" in row:
            previous = row.get("offers", {})
            structural = (
                row["spec"] != spec
                or row.get("bindings", {}) != data["targets"]
                or (row.get("base_path") or "") != data["base_path"]
            )
            defaults: dict[str, Any] = {
                "flow": None,
                "route": "legacy",
                "terms": "",
                "instructions": "",
                "steps": [],
                "fields": [],
            }
            changed = {
                env
                for env in previous.keys() | selected.keys()
                if any(
                    previous.get(env, {}).get(key, default) != selected.get(env, {}).get(key, default)
                    for key, default in defaults.items()
                )
            }
            if structural or changed or row.get("publication_stage"):
                current = await products_api.asset(row["id"])
                counts = current["access_counts"]
                affected = [states for env, states in counts.items() if structural or env in changed]
                approved = sum(states.get("approved", 0) for states in affected)
                pending = sum(states.get("pending", 0) for states in affected)
                scope = "全環境" if structural else "利用条件を変更した環境"
                message = f"{scope}で利用権{approved}件と利用申請{pending}件が終了します。"
                if row.get("publication_stage"):
                    message += "現在の公開申請も終了します。"
                if not window.confirm(message + "保存しますか？"):
                    ctx["keep_form"] = True
                    return
        asset = await products_api.update_asset(row["id"], row["revision"], data)
    else:
        asset = await products_api.create_asset(data)
    ctx.pop("editor_dirty", None)
    await go("api/" + asset["id"])
    if publish_now and not asset["published"]:
        await publication(asset)
    else:
        ctx["message"] = (
            "掲載内容を保存しました"
            if asset["published"]
            else "下書きを保存しました。仕様を確認して公開してください。"
        )


async def load_directory(_page: str) -> None:
    """編集で選択できる部署とプロジェクトを取得する。"""
    ctx["policy_directory"] = await organization_api.workspace()
    ctx["publication_policy"] = await products_api.publication_policy()
