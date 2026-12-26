"""承認済みAPIと手動リクエストの操作欄を表示する。"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from actions.console import select_asset, select_operation
from apis import client
from content.button_style import button_classes
from content.input_rules import input_rule
from content.openapi_fields import parameters, resolve
from js import document
from puepy import t
from runtime.portal_ui import action, ctx

from components import api_docs, manual_request, request_history


def select(
    label: str,
    identifier: str,
    choices: Sequence[tuple[str, str]],
    selected: str,
    change: Callable[..., Awaitable[None]],
    *,
    required: bool | None = None,
) -> None:
    """変更時の処理を持つ選択欄を描画する。"""
    with t.label(classes="field"):
        t.span(label)
        with t.select(
            id=identifier,
            classes="form-select",
            aria_label=label,
            on_change=action(change),
            required=required,
        ):
            for key, title in choices:
                t.option(title, value=key, selected=key == selected)


def operations(
    asset: dict[str, Any],
) -> dict[str, tuple[str, str, dict[str, Any], list[dict[str, Any]]]]:
    """呼び出しを許可された操作を列挙する。"""
    spec = asset["spec"]
    allowed = asset.get("allowed_operations")
    result = {}
    for path, raw in spec["paths"].items():
        item = resolve(spec, raw)
        if not isinstance(item, dict):
            continue
        for method in api_docs.METHODS:
            name = method.upper() + " " + path
            if method not in api_docs.INVOKABLE or allowed is not None and name not in allowed:
                continue
            op = item.get(method)
            if isinstance(op, dict):
                result[name] = method, path, op, parameters(spec, item, op)
    return result


def bindings(asset: dict[str, Any], name: str) -> list[tuple[dict[str, Any], str, str, str]]:
    """操作に使える認証情報を抽出する。"""
    rights = [
        r
        for r in ctx["console_rights"]
        if r["asset_id"] == asset["id"] and r["environment"] in asset["environments"]
    ]
    result = []
    for entry in api_docs.available_bindings(
        asset["id"], rights, ctx["console_keys"], ctx["me"]["subject"]
    ):
        allowed = entry[0].get("operations", {}).get(asset["id"])
        if allowed is None or name in allowed:
            result.append(entry)
    return result


def approved_view() -> None:
    """承認済み商品から実行操作を選ぶ欄を表示する。"""
    t.h2("承認済みAPIから選ぶ")
    assets = {r["asset_id"]: r["asset_name"] for r in ctx.get("console_rights", [])}
    if not assets:
        t.p("利用が承認されたAPIはありません。")
        t.a("利用申請の状況を確認", href="#/mine")
        return
    asset = ctx.get("console_asset")
    select(
        "API商品",
        "console-asset",
        [("", "選んでください"), *assets.items()],
        asset["id"] if asset else "",
        select_asset,
        required=input_rule("console-asset"),
    )
    if not asset:
        return
    request_history.favorite_control(asset["id"])
    if asset["suspended"]:
        t.p("このAPIは一時停止中です。")
        return
    choices = operations(asset)
    if not choices:
        t.p("このAPIで実行できる操作はありません。")
        return
    name = ctx.get("console_operation") or next(iter(choices))
    if name not in choices:
        t.p("選択した操作は現在利用できません。商品を選び直してください。")
        return
    select(
        "OpenAPIの操作",
        "console-operation",
        [(n, (n + "　" + o.get("summary", "")).strip()) for n, (_, _, o, _) in choices.items()],
        name,
        select_operation,
        required=input_rule("console-operation"),
    )
    method, path, op, params = choices[name]
    options = bindings(asset, name)
    context = ctx.get("console_context", {})
    env, project = context.get("env"), context.get("project")
    if env:
        options = [item for item in options if item[1:3] == (env, project)]
        t.p(f"対象環境　{api_docs.ENVIRONMENTS.get(env, env)} · {project}")
    trial = []
    if not options and env:
        rights = api_docs.approved_rights(asset, ctx["console_rights"], ctx["me"]["subject"])
        trial = [
            item
            for item in api_docs.trial_bindings(rights, ctx["me"]["personal_project"])
            if item[1:3] == (env, project)
        ]
    if not options and not trial:
        t.p("この操作を実行できる認証情報がありません。")
        t.a("APIキーを作成・管理する", href="#/keys")
        return
    if op.get("description"):
        t.p(op["description"])
    body = resolve(asset["spec"], op.get("requestBody", {}))
    available = options or trial
    initial = "" if trial and len(available) > 1 else "0"

    def destination(selected: str, entered: dict[int, str]) -> str:
        if not selected:
            return "利用環境を選択してください。"
        _, env, project, _ = available[int(selected)]
        base = method.upper() + " " + client.invocation_path(asset, env, project)
        try:
            return base + api_docs.build_location(asset["spec"], path, params, entered)
        except client.InputError as error:
            return base + path + "　" + str(error)

    def update_destination(event: Any) -> None:
        entered = {
            i: api_docs.value(f"console-call-param-{i}")
            for i, param in enumerate(params)
            if param["in"] in ("query", "path")
        }
        document.getElementById("console-destination").textContent = destination(
            api_docs.value("console-call-key"), entered
        )

    draft = ctx.get("console_draft", {})
    entered = {
        i: draft.get("params", {}).get(param["in"] + ":" + param["name"], "")
        for i, param in enumerate(params)
    }
    if draft.get("from_specification"):
        t.p("商品・環境・操作とパスの入力を引き継ぎました。", role="status")
    t.p("送信先")
    t.code(destination(initial, entered), id="console-destination")
    with t.div(on_input=update_destination, on_change=update_destination):
        api_docs.try_operation(
            asset["spec"],
            asset,
            options or trial,
            method,
            path,
            params,
            body,
            "console-call",
            binding_label="認証情報・プロジェクト・環境",
            submit_label="この操作を実行",
            draft=ctx.get("console_draft", {}),
            issue_key=api_docs.trial_key_issuer(asset) if trial else None,
        )


def console_view() -> None:
    """承認済みAPIと手動実行の欄を組み立てる。"""
    modes = (("approved", "承認済みAPI"), ("direct", "URL直接入力"))
    mode = ctx.get("console_mode", "approved")

    def choose(event: Any) -> None:
        selected = str(event.currentTarget.value)
        ctx["console_mode"] = selected
        for key, _ in modes:
            document.getElementById("console-mode-" + key).setAttribute(
                "aria-pressed", str(key == selected).lower()
            )
            document.getElementById("console-panel-" + key).hidden = key != selected

    with t.div(role="group", aria_label="リクエストの入力方式", classes="work-tabs"):
        for key, label in modes:
            t.button(
                label,
                id="console-mode-" + key,
                type="button",
                value=key,
                aria_pressed=str(key == mode).lower(),
                aria_controls="console-panel-" + key,
                classes=button_classes("view"),
                on_click=choose,
            )
        if "console-history" in (ctx.get("me") or {}).get("allowed_screens", ()):
            t.a("実行履歴", href="#/console-history")
    with t.div(
        id="console-panel-approved", hidden=mode != "approved", classes="work-pair client-panels"
    ):
        with t.section(classes="box"):
            approved_view()
        with t.section(classes="work-panel response-panel"):
            t.h2("レスポンス", data_icon="code")
            t.pre(
                "まだ送信していません。", id="console-call-response", classes="code", aria_live="polite"
            )
    with t.div(id="console-panel-direct", hidden=mode != "direct", classes="work-pair client-panels"):
        manual_request.view()
    request_history.shortcuts()
