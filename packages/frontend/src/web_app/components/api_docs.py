"""OpenAPIの仕様と認証付き実行フォームを表示する。"""

from __future__ import annotations

import asyncio
import json
import re
import shlex
from collections.abc import Awaitable, Callable, Sequence
from time import perf_counter
from typing import Any
from urllib.parse import quote, unquote, urlencode

from apis import access as access_api
from apis import client
from apis.invocation import CREDENTIAL_MODES, credential_headers, fetch
from content.application_status import active_applications
from content.button_style import button_classes
from content.input_rules import input_rule
from content.openapi_fields import parameters, resolve
from js import document, window
from puepy import t
from routing.audit_navigation import trace_lookup
from routing.portal_navigation import go
from runtime.console_path import create_path_handoff
from runtime.portal_ui import action, ctx, viewer
from runtime.request_history import console_url, remember

METHODS = ("get", "post", "put", "patch", "delete", "head", "options", "trace")
INVOKABLE = frozenset(("get", "post", "put", "patch", "delete"))
ENVIRONMENTS = {"sandbox": "検証", "staging": "準本番", "production": "本番"}

JSON_TOKEN = re.compile(
    r'(?P<string>"(?:[^"\\]|\\.)*")|(?P<number>-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)'
    r"|(?P<boolean>true|false)|(?P<null>null)|(?P<punctuation>[\s{},:\[\]]+)"
)


def schema_block(spec: dict[str, Any], schema: Any) -> None:
    """参照を解決し、整形したJSONの字下げと文字列を保ってスキーマを色分けする。"""
    source = json.dumps(resolve(spec, schema), ensure_ascii=False, indent=2)
    with t.pre(classes="code json-schema"):
        for token in JSON_TOKEN.finditer(source):
            kind = token.lastgroup
            if kind == "punctuation":
                t(token.group())
                continue
            if kind == "string" and source.startswith(":", token.end()):
                kind = "key"
            t.span(token.group(), classes=f"json-{kind}")


def type_name(spec: dict[str, Any], schema: dict[str, Any]) -> str:
    """スキーマの型を表示用に整える。"""
    schema = resolve(spec, schema)
    if not isinstance(schema, dict):
        return "任意" if schema else "許可なし"
    kind = schema.get("type")
    if isinstance(kind, list):
        return " / ".join(kind)
    if kind == "array":
        items = schema.get("items", {})
        name = items.get("$ref", "").split("/")[-1] if isinstance(items, dict) else ""
        return "array[" + (name or type_name(spec, items)) + "]"
    for group in ("oneOf", "anyOf", "allOf"):
        if group in schema:
            return group
    return str(kind or ("object" if "properties" in schema else "任意"))


def data_schema(spec: dict[str, Any], media: dict[str, Any]) -> None:
    """データスキーマを描画する。"""
    schema = media.get("schema")
    if schema is not None:
        schema_block(spec, schema)


def media_docs(spec: dict[str, Any], content: dict[str, Any]) -> None:
    """メディア形式ごとの仕様を描画する。"""
    for media_type, media in content.items():
        if not isinstance(media, dict):
            continue
        with t.details():
            t.summary(media_type + " のスキーマ")
            data_schema(spec, media)


def available_bindings(
    asset_id: str, rights: list[dict[str, Any]], keys: list[dict[str, Any]], subject: str
) -> list[tuple[dict[str, Any], str, str, str]]:
    """利用可能な認証情報と環境を組み合わせる。"""
    options = []
    seen = set()
    for key in keys:
        if key.get("mode") not in CREDENTIAL_MODES:
            continue
        if key.get("revoked") or key.get("revoked_at") or not key.get("can_portal_exchange", True):
            continue
        if key.get("api_ids") and asset_id not in key["api_ids"]:
            continue
        if key.get("users") and subject not in key["users"]:
            continue
        personal = key["kind"] == "personal"
        if personal and key.get("creator") != subject:
            continue
        for grant in rights:
            if (
                grant["asset_id"] != asset_id
                or grant["status"] != "approved"
                or grant["project"] != key["project"]
                or grant.get("subject")
                and (not personal or grant["subject"] != subject)
            ):
                continue
            key_env = key["id"], grant["environment"]
            if key_env in seen:
                continue
            seen.add(key_env)
            env = grant["environment"]
            label = f"{key['name']}（{'個人' if personal else '共有'}） · {key['project']} · {ENVIRONMENTS.get(env, env)}"
            if mode := CREDENTIAL_MODES.get(key.get("mode", "")):
                label += " · " + mode
            options.append((key, env, key["project"], label))
    return options


def approved_rights(
    asset: dict[str, Any], rights: list[dict[str, Any]], subject: str
) -> list[dict[str, Any]]:
    """対象者の承認済み申請を抽出する。"""
    return [
        grant
        for grant in rights
        if grant["asset_id"] == asset["id"]
        and grant["status"] == "approved"
        and grant["environment"] in asset["environments"]
        and grant.get("subject") in (None, "", subject)
    ]


def trial_bindings(
    rights: list[dict[str, Any]], personal_project: str
) -> list[tuple[dict[str, Any] | None, str, str, str]]:
    """試行できるプロジェクトと環境を列挙する。"""
    options = {}
    for grant in rights:
        project, env = grant["project"], grant["environment"]
        label = "個人利用" if project == personal_project else project
        options[(project, env)] = (None, env, project, f"{label} · {ENVIRONMENTS.get(env, env)}")
    return list(options.values())


def trial_key_issuer(asset: dict[str, Any]) -> Callable[[str], Awaitable[dict[str, Any]]]:
    """同じプロジェクトの試行用認証情報を再利用する発行関数を作る。"""
    keys = {}
    lock = asyncio.Lock()

    async def issue(project: str) -> dict[str, Any]:
        async with lock:
            if project not in keys:
                keys[project] = await access_api.issue(
                    {
                        "name": ("API Docs · " + asset["name"])[:120],
                        "project": project,
                        "kind": "personal",
                        "mode": "bearer",
                        "api_ids": [asset["id"]],
                        "ttl_minutes": 1,
                    }
                )
            return keys[project]

    return issue


def value(element_id: str) -> str:
    """入力要素の値を読み取る。"""
    return str(document.getElementById(element_id).value)


def param_values(spec: dict[str, Any], param: dict[str, Any], value_text: str) -> Any:
    """入力値をOpenAPIの型に変換する。"""
    schema = resolve(spec, param.get("schema", {}))
    kind = schema.get("type") if isinstance(schema, dict) else ""
    if kind in ("array", "object"):
        try:
            data = json.loads(value_text)
        except ValueError as exc:
            raise client.InputError(f"{param['name']} はJSONで指定してください") from exc
        if not isinstance(data, list if kind == "array" else dict):
            raise client.InputError(f"{param['name']} の型は {kind} です")
        return data
    return value_text


def stringify(value: object) -> str:
    """値を送信用の文字列に整える。"""
    return (
        value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    )


def build_location(
    spec: dict[str, Any], path: str, params: list[dict[str, Any]], entered: dict[int, str]
) -> str:
    """パスとクエリをOpenAPIの規則で組み立てる。"""
    decoded_path = unquote(path)
    if (
        not path.startswith("/")
        or any(c in decoded_path for c in ("?", "#", "\\"))
        or any(p in (".", "..") for p in decoded_path.split("/"))
        or any(ord(c) < 32 for c in decoded_path)
    ):
        raise client.InputError("この操作パスをポータルから呼び出すことはできません")
    query: list[tuple[str, str]] = []
    for i, param in enumerate(params):
        where, name = param["in"], param["name"]
        if where not in ("path", "query"):
            continue
        text = entered.get(i, "")
        if text == "":
            if where == "path" or param.get("required"):
                raise client.InputError(f"{name} を入力してください")
            continue
        data = param_values(spec, param, text)
        style = param.get("style", "form" if where == "query" else "simple")
        explode = param.get("explode", style == "form")
        seq = [stringify(v) for v in data] if isinstance(data, list) else []
        pairs = [(k, stringify(v)) for k, v in data.items()] if isinstance(data, dict) else []
        if where == "path":
            if style != "simple":
                raise client.InputError("この操作の実行には simple 形式のパスパラメータが必要です")
            if isinstance(data, list):
                encoded = ",".join(quote(v, safe="") for v in seq)
            elif isinstance(data, dict):
                sep = "=" if explode else ","
                encoded = ",".join(quote(k, safe="") + sep + quote(v, safe="") for k, v in pairs)
            else:
                encoded = quote(stringify(data), safe="")
            if encoded in (".", ".."):
                raise client.InputError(f"{name} の値を確認してください")
            path = path.replace("{" + name + "}", encoded)
        elif isinstance(data, dict) and style == "deepObject":
            query.extend((f"{name}[{k}]", v) for k, v in pairs)
        elif isinstance(data, dict) and style == "form" and explode:
            query.extend(pairs)
        elif isinstance(data, list) and style == "form" and explode:
            query.extend((name, v) for v in seq)
        else:
            sep = {"pipeDelimited": "|", "spaceDelimited": " "}.get(style, ",")
            items = [s for pair in pairs for s in pair] if isinstance(data, dict) else seq
            query.append((name, sep.join(items) if isinstance(data, (list, dict)) else stringify(data)))
    if "{" in path or "}" in path:
        raise client.InputError("必要なパスパラメータが仕様に定義されていません")
    return path + ("?" + urlencode(query) if query else "")


def option_list(
    label: str,
    element_id: str,
    choices: Sequence[tuple[str, str]],
    selected: str = "",
    *,
    required: bool | None = None,
) -> None:
    """ラベル付きの選択欄を表示する。"""
    with t.label(classes="field"):
        t.span(label)
        with t.select(id=element_id, classes="form-select", aria_label=label, required=required):
            for key, text in choices:
                t.option(text, value=key, selected=key == selected)


def input_param(spec: dict[str, Any], param: dict[str, Any], element_id: str, entered: str = "") -> None:
    """パラメーターの入力欄を表示する。"""
    schema = resolve(spec, param.get("schema", {}))
    field = next(iter(param["content"].values())) if param.get("content") else param
    sample = explicit_example(spec, field, schema.get("default") if isinstance(schema, dict) else None)
    with t.label(classes="field"):
        required = input_rule("trial-param", bool(param.get("required")), path=param["in"] == "path")
        t.span(param["name"] + "（" + param["in"] + "）" + ("" if required else "（任意）"))
        if isinstance(schema, dict) and "enum" in schema:
            with t.select(
                id=element_id,
                required=required,
                classes="form-select",
            ):
                t.option("選択してください", value="")
                for val in schema["enum"]:
                    t.option(stringify(val), value=stringify(val), selected=stringify(val) == entered)
        else:
            t.input(
                id=element_id,
                value=entered,
                classes="form-control",
                required=required,
                placeholder=stringify(sample) if sample is not None else type_name(spec, schema),
            )

    if sample is not None:

        def use_example(event: Any) -> None:
            document.getElementById(element_id).value = stringify(sample)

        t.button("入力例を使用", type="button", classes=button_classes("view"), on_click=use_example)


def curl_command(url: str, options: dict[str, Any]) -> str:
    """実行内容を再現するcurlコマンドを作る。"""
    args = ["curl", "--globoff", "--request", shlex.quote(options["method"]), "--url", shlex.quote(url)]
    for name, val in options["headers"].items():
        header = (
            '"Authorization: Bearer ${ACCESS_TOKEN}"'
            if name.lower() == "authorization"
            else shlex.quote(f"{name}: {val}")
        )
        args.extend(["--header", header])
    if "body" in options:
        args.extend(["--data-raw", shlex.quote(options["body"])])
    return " ".join(
        (("\\\n  " + arg) if arg.startswith("--") and arg != "--globoff" else arg) for arg in args
    )


def explicit_example(spec: dict[str, Any], media: dict[str, Any], fallback: Any) -> Any:
    """入力項目または参照先スキーマから明示された入力例を選ぶ。"""
    if "example" in media:
        return media["example"]
    for entry in media.get("examples", {}).values():
        resolved = resolve(spec, entry)
        if isinstance(resolved, dict) and "value" in resolved:
            return resolved["value"]

    schema = resolve(spec, media.get("schema", {}))
    if isinstance(schema, dict):
        if "example" in schema:
            return schema["example"]
        if schema.get("examples"):
            return schema["examples"][0]
    return fallback


def body_example(spec: dict[str, Any], media: dict[str, Any]) -> Any:
    """過去に登録した例のない本文に限りスキーマから値を組み立てる。"""
    missing = object()
    value = explicit_example(spec, media, missing)
    if value is not missing:
        return value

    def sample(node: Any, depth: int) -> Any:
        schema = resolve(spec, node)
        if depth > 6 or not isinstance(schema, dict):
            return None
        for key in ("example", "const", "default"):
            if key in schema:
                return schema[key]
        for key in ("examples", "enum"):
            if schema.get(key):
                return schema[key][0]
        kind = schema.get("type")
        if isinstance(kind, list):
            kind = next((item for item in kind if item != "null"), "null")
        if kind == "array":
            return [sample(schema.get("items"), depth + 1)]
        if kind == "object" or "properties" in schema:
            return {k: sample(v, depth + 1) for k, v in schema.get("properties", {}).items()}
        if kind in ("integer", "number"):
            return schema.get("minimum", 0)
        return {"boolean": False, "null": None}.get(kind, "") if isinstance(kind, str) else {}

    return sample(media.get("schema", {}), 0)


def try_operation(
    spec: dict[str, Any],
    asset: dict[str, Any],
    bindings: Sequence[tuple[dict[str, Any] | None, str, str, str]],
    method: str,
    path: str,
    params: list[dict[str, Any]],
    body: dict[str, Any],
    prefix: str,
    *,
    draft: dict[str, Any] | None = None,
    binding_label: str = "利用する認証情報と環境",
    submit_label: str = "認証して実行",
    issue_key: Callable[[str], Awaitable[dict[str, Any]]] | None = None,
) -> None:
    """認証・送信・応答の操作欄を表示する。"""
    draft = draft or {}
    choices = [(str(i), b[3]) for i, b in enumerate(bindings)]
    if issue_key and len(choices) > 1:
        choices.insert(0, ("", "選んでください"))
    option_list(
        binding_label,
        prefix + "-key",
        choices,
        required=input_rule("trial-binding"),
    )
    if prefix.startswith("docs-"):

        async def open_client() -> None:
            selected = value(prefix + "-key")
            if not selected:
                raise client.InputError("利用するプロジェクトと環境を選んでください")
            _, env, project, _ = bindings[int(selected)]
            operation = method.upper() + " " + path
            target = console_url(asset["id"], operation, env, project)
            path_values = {
                param["name"]: value(prefix + f"-param-{index}")
                for index, param in enumerate(params)
                if param["in"] == "path"
            }
            handoff = create_path_handoff(viewer(), asset, operation, env, project, path_values)
            if handoff is None:
                await go(target)
            else:
                await go(target, console_path=handoff)

        t.button(
            "この操作をAPIクライアントで試す",
            type="button",
            classes=button_classes("view"),
            on_click=action(open_client),
        )
    for i, param in enumerate(params):
        if param["in"] in ("query", "path"):
            input_param(
                spec,
                param,
                prefix + f"-param-{i}",
                draft.get("params", {}).get(param["in"] + ":" + param["name"], ""),
            )
    content = body.get("content", {})
    if content:

        def update_media(text: str) -> None:
            document.getElementById(prefix + "-media").required = input_rule(
                "trial-media", bool(body.get("required") or text.strip())
            )

        option_list(
            "本文の形式（本文送信時は必須）",
            prefix + "-media",
            [(k, k) for k in content],
            draft.get("media", ""),
            required=input_rule(
                "trial-media", bool(body.get("required") or draft.get("body", "").strip())
            ),
        )
        with t.label(classes="field"):
            t.span("送信するリクエスト本文" + ("" if body.get("required") else "（任意）"))
            t.textarea(
                draft.get("body", ""),
                id=prefix + "-body",
                classes="form-control",
                required=input_rule("trial-body", bool(body.get("required"))),
                on_input=lambda event: update_media(str(event.target.value)),
            )

        def use_body_example(event: Any) -> None:
            media = content[value(prefix + "-media")]
            media_type = value(prefix + "-media")
            sample = body_example(spec, media)
            example_text = (
                json.dumps(sample, ensure_ascii=False, indent=2)
                if media_type == "application/json" or media_type.endswith("+json")
                else stringify(sample)
            )

            document.getElementById(prefix + "-body").value = example_text
            update_media(example_text)

        t.button(
            "本文の入力例を使用",
            type="button",
            classes=button_classes("view"),
            on_click=use_body_example,
        )

    with t.label(classes="scope-choice"):
        t.input(type="checkbox", id=prefix + "-save-inputs", required=input_rule("trial-history"))
        t.span("パラメータと本文もこの端末の履歴に保存")

    async def send(button: Any, out: Any) -> None:
        subject = (ctx.get("me") or {}).get("subject")
        try:
            selected = value(prefix + "-key")
            if not selected:
                raise client.InputError("利用するプロジェクトと環境を選んでください")
            key, env, project, _ = bindings[int(selected)]
            entered = {
                i: value(prefix + f"-param-{i}")
                for i, p in enumerate(params)
                if p["in"] in ("query", "path")
            }
            location = build_location(spec, path, params, entered)
            headers: dict[str, str] = {}
            opts = {"method": method.upper(), "headers": headers, "redirect": "error"}
            if content:
                text = value(prefix + "-body")
                if not text and body.get("required"):
                    raise client.InputError("リクエスト本文を入力してください")
                if text:
                    media = value(prefix + "-media")
                    if media == "application/json" or media.endswith("+json"):
                        try:
                            json.loads(text)
                        except ValueError as exc:
                            raise client.InputError(
                                "リクエスト本文は正しいJSONで入力してください"
                            ) from exc
                    headers["Content-Type"] = media
                    opts["body"] = text
            if issue_key:
                key = await issue_key(project)
                if not button.isConnected:
                    return
            headers.update(await credential_headers(key))
            if not button.isConnected:
                return
            url = str(window.location.origin) + client.invocation_path(asset, env, project) + location
            document.getElementById(prefix + "-curl").textContent = curl_command(url, opts)
            document.getElementById(prefix + "-replay").hidden = False
            audit = document.getElementById(prefix + "-audit")
            saved = {}
            if document.getElementById(prefix + "-save-inputs").checked:
                saved = {
                    "params": {params[i]["in"] + ":" + params[i]["name"]: v for i, v in entered.items()},
                    "body": opts.get("body", ""),
                    "media": headers.get("Content-Type", ""),
                }
            started = perf_counter()
            result = await fetch(url, **opts)
            remember(
                {
                    "asset": asset["id"],
                    "operation": method.upper() + " " + path,
                    "env": env,
                    "project": project,
                    "status": result.status,
                    "draft": saved,
                },
                subject,
            )
            trace = result.headers.get("x-request-id", "")
            if trace:
                audit.dataset.trace = trace
                audit.hidden = False
            response = await result.string()
            elapsed_ms = (perf_counter() - started) * 1000
            if len(response) <= 12000:
                raw_response = response
                try:
                    response = json.dumps(json.loads(raw_response), ensure_ascii=False, indent=2)
                except ValueError:
                    response = raw_response
            if len(response) > 12000:
                response = response[:12000] + "\n（先頭12,000文字まで表示）"
            success = 200 <= result.status < 300
            out.className = "code " + ("http-success" if success else "http-failure")
            out.textContent = (
                f"{'成功' if success else '失敗'}　HTTP {result.status}\n"
                f"所要時間（ブラウザー計測）　{elapsed_ms:.1f} ms"
                f"\nリクエストID　{trace}\n{response}"
            )
        except Exception as exc:
            client.report(
                exc,
                method.upper() + " " + path,
                route="/api/invoke/{key}/{environment}/{project}/{tail:path}",
            )
            out.className = "code http-failure"
            out.textContent = "実行できませんでした。 " + str(exc)
        finally:
            button.disabled = False
            button.removeAttribute("aria-busy")
            button.textContent = submit_label

    def submit(event: Any) -> None:
        button = event.currentTarget
        if button.disabled:
            return
        button.disabled = True
        button.setAttribute("aria-busy", "true")
        button.textContent = "実行中"
        document.getElementById(prefix + "-audit").hidden = True
        document.getElementById(prefix + "-replay").hidden = True
        document.getElementById(prefix + "-copied").textContent = ""
        out = document.getElementById(prefix + "-response")
        out.textContent = "呼び出し中…"
        asyncio.ensure_future(send(button, out))

    async def copy_and_report() -> None:
        try:
            await window.navigator.clipboard.writeText(
                document.getElementById(prefix + "-curl").textContent
            )
            notice = document.getElementById(prefix + "-copied")
            notice.textContent = "✓ コピーしました"
            await asyncio.sleep(2)
            notice.textContent = ""
        except Exception:
            document.getElementById(
                prefix + "-copied"
            ).textContent = "コマンドを選択してコピーしてください"

    def audit_lookup(event: Any) -> None:
        action(trace_lookup, str(event.currentTarget.dataset.trace))(event)

    t.button(submit_label, type="button", classes=button_classes("execute"), on_click=submit)
    if prefix != "console-call":
        t.pre("", id=prefix + "-response", classes="code", aria_live="polite")
    with t.section(id=prefix + "-replay", hidden=True):
        t.h4("今回のcurlコマンド")
        t.p("シェル変数 ACCESS_TOKEN に、この認証情報の有効なアクセストークンを設定してください。")
        t.pre("", id=prefix + "-curl", classes="code")
        with t.div(classes="btn-grouping"):
            t.button(
                "コマンドをコピー",
                type="button",
                classes=button_classes("execute"),
                on_click=lambda event: asyncio.ensure_future(copy_and_report()),
            )
            t.button(
                "この実行の業務操作履歴",
                type="button",
                classes=button_classes("view"),
                hidden=True,
                id=prefix + "-audit",
                on_click=audit_lookup,
            )
            t.span("", role="status", id=prefix + "-copied")


def mock_responses(spec: dict[str, Any], operation: dict[str, Any]) -> None:
    """公開済みの操作にある応答例を、送信せずにステータス別に表示する。"""
    missing = object()
    with t.details(classes="mock-responses"):
        t.summary("模擬実行（送信しない）")
        for code, raw in operation.get("responses", {}).items():
            if code.startswith("x-"):
                continue
            response = resolve(spec, raw)
            with t.details():
                t.summary(f"HTTP {code}　{response.get('description', '')}".rstrip())
                content = response.get("content", {})
                if not content:
                    t.p("この応答に本文の定義はありません。")
                for media_type, media in content.items():
                    t.strong(media_type)
                    sample = explicit_example(spec, media, missing)
                    if sample is missing:
                        t.p("この形式の応答例は仕様に登録されていません。")
                    else:
                        t.pre(
                            sample
                            if isinstance(sample, str) and "json" not in media_type
                            else json.dumps(sample, ensure_ascii=False, indent=2),
                            classes="code",
                        )


def operation_definition(
    spec: dict[str, Any],
    operation: dict[str, Any],
    params: list[dict[str, Any]],
    body: dict[str, Any],
    *,
    public_examples: bool = False,
) -> None:
    """操作のパラメーター・公開仕様に明記された入力例・応答仕様を表示する。"""
    missing = object()
    if operation.get("description"):
        t.p(operation["description"])
    if params:
        t.h3("パラメータ")
    for p in params:
        required = "必須" if p["in"] == "path" or p.get("required") else "任意"
        t.p(
            f"{p['name']}（{p['in']} / {type_name(spec, p.get('schema', {}))} / {required}） {p.get('description', '')}"
        )
        if public_examples and p["in"] in ("path", "query"):
            example = explicit_example(spec, p, missing)
            if example is not missing:
                with t.p(classes="muted"):
                    t.span("入力例　")
                    t.code(stringify(example))
    if body:
        t.h3("リクエスト本文")
        if body.get("description"):
            t.p(body["description"])
        media_docs(spec, body.get("content", {}))
    t.h3("レスポンス")
    for code, raw_response in operation.get("responses", {}).items():
        if code.startswith("x-"):
            continue
        response = resolve(spec, raw_response)
        t.p(f"{code}　{response.get('description', '')}")
        media_docs(spec, response.get("content", {}))


def view(
    asset: dict[str, Any],
    rights: list[dict[str, Any]],
    keys: list[dict[str, Any]],
    *,
    subject: str,
    personal_project: str,
) -> None:
    """操作定義と実行欄を並べて表示する。"""
    spec = asset["spec"]
    requested_envs = {env for _, _, env in active_applications(asset, rights, subject)}
    rights = approved_rights(asset, rights, subject)
    bindings = available_bindings(asset["id"], rights, keys, subject)
    trial = trial_bindings(rights, personal_project) if not bindings else []
    issue_key = trial_key_issuer(asset) if trial else None
    with t.section(classes="box api-docs", id="api-operations", tabindex="-1"):
        t.h2("API仕様", data_icon="code")
        info = spec.get("info", {})
        t.p(
            f"{info.get('title', asset['name'])} · {info.get('version', '')} · OpenAPI {spec.get('openapi', '')}"
        )
        if info.get("description") and info["description"] != asset.get("summary"):
            t.p(info["description"])
        t.h3("API操作一覧")
        if bindings:
            t.p("利用する操作を選ぶと、説明と呼び出し欄が表示されます。", classes="muted")
        index = 0
        for path, raw in spec["paths"].items():
            item = resolve(spec, raw)
            if not isinstance(item, dict):
                continue
            for method in METHODS:
                if method not in item:
                    continue
                name = method.upper() + " " + path
                allowed = asset.get("allowed_operations")
                if allowed is not None and name not in allowed:
                    continue
                usable = [
                    entry
                    for entry in bindings
                    if asset["id"] not in entry[0].get("operations", {})
                    or name in entry[0]["operations"][asset["id"]]
                ]
                if bindings and not usable:
                    continue
                operation = item[method]
                params = parameters(spec, item, operation)
                body = resolve(spec, operation.get("requestBody", {}))
                with t.details(classes="doc-operation", open=index == 0 and not bindings):
                    summary = operation.get("summary") or operation.get("operationId", "")
                    with t.summary(aria_label=f"{name}　{summary}".rstrip()):
                        t.span(method.upper(), classes="method-badge")
                        t.span(" " + path)
                        if summary:
                            t.span(" " + summary, classes="operation-name")
                    with t.div(classes="operation-columns"):
                        with t.div(classes="operation-definition"):
                            operation_definition(
                                spec,
                                operation,
                                params,
                                body,
                                public_examples=bool(asset.get("published")),
                            )
                            if asset.get("published"):
                                mock_responses(spec, operation)
                        with t.section(classes="operation-console"):
                            t.h3("この操作を呼び出す", data_icon="box")
                            if method not in INVOKABLE:
                                t.p("このメソッドはポータルから実行できません。")
                            elif asset.get("suspended"):
                                t.p("このAPIは一時停止中です。")
                            elif usable:
                                try_operation(
                                    spec, asset, usable, method, path, params, body, f"docs-{index}"
                                )
                            elif trial:
                                t.p("初回の実行時に、このAPI専用の個人認証情報を発行します。")
                                try_operation(
                                    spec,
                                    asset,
                                    trial,
                                    method,
                                    path,
                                    params,
                                    body,
                                    f"docs-{index}",
                                    binding_label="プロジェクトと利用環境",
                                    submit_label="短期認証で呼び出す",
                                    issue_key=issue_key,
                                )
                            else:
                                t.p("呼び出しには利用申請の承認が必要です。")
                                t.a("申請の状況を確認する", href="#/mine")
                            if (
                                asset.get("published")
                                and method in INVOKABLE
                                and not asset.get("suspended")
                            ):
                                for env in asset["environments"]:
                                    if env not in requested_envs:
                                        t.a(
                                            ENVIRONMENTS.get(env, env) + "の利用申請",
                                            href="#/apply/"
                                            + asset["id"]
                                            + "?"
                                            + urlencode({"env": env}),
                                        )
                index += 1
        if not index:
            t.p("この利用者と認証情報で許可されている操作はありません。")
        if spec.get("components", {}).get("schemas"):
            with t.details():
                t.summary("データモデル")
                for name, raw in spec["components"]["schemas"].items():
                    t.h3(name)
                    schema_block(spec, raw)
