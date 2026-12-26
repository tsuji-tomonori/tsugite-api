"""掲載商品の登録と編集を扱う。"""

from __future__ import annotations

import re
from typing import Any

from apis import client
from apis import organization as organization_api
from apis import products as products_api
from components import product_views
from components.tag_picker import merged_tags
from content.input_rules import PRODUCT_DESCRIPTION_LENGTH_ERROR, PRODUCT_DESCRIPTION_MAX
from content.portal_labels import DRAFT_SAVED, PUBLISHED_SAVED
from js import document, window
from routing.portal_navigation import go
from runtime.portal_ui import ctx, route, route_params, value

from actions.definition_preview import DefinitionEditor
from actions.listing_data import publication


def slug_error(slug: str) -> str:
    """入力中と保存時で同じ識別名の形式を検査する。"""
    if not slug:
        return "API識別名を入力してください"
    elif len(slug) > 63 or not re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", slug):
        return "API識別名は63文字以内で、半角英小文字で始め、英小文字・数字・単語間のハイフンで入力してください。"
    return ""


async def listing_input(editor: DefinitionEditor | None) -> dict[str, Any]:
    """保存と事前確認に共通する入力を読み、修正が必要な欄をまとめる。"""
    summary = value("summary")
    if len(summary) > PRODUCT_DESCRIPTION_MAX:
        raise client.FieldError({"summary": PRODUCT_DESCRIPTION_LENGTH_ERROR})
    editing = route().startswith("edit/")
    slug = (ctx["detail"].get("slug") if editing else "") or value("api-slug").strip()
    errors = {}
    if not editing and (problem := slug_error(slug)):
        errors["api-slug"] = problem
    chosen = {env: value(env) for env in product_views.ENV if value(env)}
    if not chosen:
        errors["sandbox"] = "接続先を一つ以上選んでください"
    owners = ctx["me"].get("owners", [])
    owner = owners[0] if len(owners) == 1 else ""
    if editing:
        owner = ctx["detail"].get("owner") or owner
    elif len(owners) > 1:
        owner = value("listing-owner")
        if not owner:
            errors["listing-owner"] = "提供プロジェクトを選んでください"
    for env, target in chosen.items():
        if target == product_views.PUBLIC_URL:
            url = value("url-" + env).strip()
            if not url.startswith("https://") or len(url) <= 8:
                errors["url-" + env] = "https:// で始まる公開ベースURLを入力してください"
            chosen[env] = url
        else:
            assigned = ctx["me"]["targets"][target]["owner"]
            if owner and owner != assigned:
                errors[env] = "同じ提供プロジェクトの接続先を指定してください"
            owner = owner or assigned
    if not owner:
        errors["listing-owner"] = "提供プロジェクトを選んでください"
    tags = []
    try:
        tags = merged_tags(
            value("catalog-tags"),
            ctx.get("policy_directory", {}).get("product_tags", {}),
            ctx["detail"].get("tags", []) if editing else [],
        )
    except client.FieldError as exc:
        errors.update(exc.fields)
    spec = {}
    try:
        spec = await (editor or DefinitionEditor()).definition()
    except client.FieldError as exc:
        errors.update(exc.fields)
    name = value("name").strip()
    if not name:
        errors["name"] = "API名を入力してください"
    selected = {}
    for env in chosen:
        try:
            selected[env] = product_views.read_offer(env, value)
        except client.InputError as exc:
            errors["offer-" + env + "-route"] = str(exc)
    if errors:
        raise client.FieldError(errors)
    info = spec["info"]
    data = {
        "tags": tags,
        "release_note": value("release-note"),
        "offers": selected,
        "base_path": value("base-path"),
        "name": name,
        "slug": slug or None,
        "summary": summary or info.get("description") or info.get("title", ""),
        "owner": owner,
        "targets": chosen,
        "spec": spec,
    }
    if responsible := value("responsible"):
        data["responsible"] = responsible
    elif editing:
        data["responsible"] = None
    return data


def impact_lines(result: dict[str, Any]) -> list[str]:
    """環境別の終了件数と仕様上の注意点を表示順に並べる。"""
    lines = [
        f"{label}　終了する利用権 {counts['approved']}件・審査中の申請 {counts['pending']}件"
        for env, label in product_views.ENV.items()
        if (counts := result["environments"].get(env)) is not None
    ]
    for key, label in (
        ("warnings", "既存呼び出しへの注意"),
        ("added", "追加"),
        ("removed", "削除"),
        ("changed", "変更"),
    ):
        lines.extend(label + "：" + entry for entry in result[key])
    if not result["definition_changed"]:
        lines.append("OpenAPI定義に変更はありません。")
    else:
        lines.append(
            "入力条件と成功応答への影響を表示しています。「要確認」の項目は変更前後の定義を確認してください。"
        )
    return lines


async def show_impact(editor: DefinitionEditor) -> None:
    """編集中の版から最新の影響を取得し、入力欄を維持して表示する。"""
    panel = document.getElementById("listing-impact")
    revision = panel.dataset.generation
    data = await listing_input(editor)
    row = ctx["detail"]
    result = await products_api.change_preview(row["id"], row["revision"], data)
    if panel.isConnected and panel.dataset.generation == revision:
        panel.textContent = "\n".join(impact_lines(result))
    ctx["keep_form"] = True


async def register(publish_now: bool = False, editor: DefinitionEditor | None = None) -> None:
    """フォームの入力を商品として保存する。"""
    editing = route().startswith("edit/")
    data = await listing_input(editor)
    if editing:
        row = ctx["detail"]
        if "spec" in row:
            result = await products_api.change_preview(row["id"], row["revision"], data)
            if any(any(counts.values()) for counts in result["environments"].values()) or row.get(
                "publication_stage"
            ):
                lines = impact_lines(result)
                if row.get("publication_stage"):
                    lines.append("現在の公開申請も終了します。")
                if not window.confirm("\n".join([*lines, "保存しますか？"])):
                    ctx["keep_form"] = True
                    return
        asset = await products_api.update_asset(row["id"], row["revision"], data)
    else:
        if original := route_params().get("version_of"):
            data["version_of"] = original
        try:
            asset = await products_api.create_asset(data)
        except client.ResponseError as exc:
            if exc.status == 409 and str(exc) == "このAPI識別名はすでに使われています":
                raise client.FieldError({"api-slug": str(exc)}) from exc
            raise
    ctx.pop("editor_dirty", None)
    await go("api/" + asset["id"])
    if publish_now and not asset["published"]:
        await publication(asset)
    else:
        ctx["message"] = PUBLISHED_SAVED if asset["published"] else DRAFT_SAVED


async def load_directory(_page: str) -> None:
    """編集で選択できる部署とプロジェクトを取得する。"""
    ctx["policy_directory"] = await organization_api.workspace()
    ctx["publication_policy"] = await products_api.publication_policy()
