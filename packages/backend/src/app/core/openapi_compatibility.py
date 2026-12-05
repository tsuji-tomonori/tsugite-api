"""変更前後のOpenAPIから既存の呼び出しへの影響を比較する。"""

import json
from urllib.parse import unquote

from app.core.openapi import path_items

METHODS = ("get", "post", "put", "patch", "delete", "head", "options", "trace")
INFORMATION = {"title", "description", "example", "examples", "deprecated", "$comment"}
SUPPORTED = {"type", "nullable", "enum", "required", "properties", "items"}


def resolved(spec, value):
    seen = set()
    while isinstance(value, dict) and "$ref" in value:
        ref = value["$ref"]
        if not isinstance(ref, str) or not ref.startswith("#/") or ref in seen:
            return None
        if value.keys() - {"$ref", *INFORMATION}:
            return None
        seen.add(ref)
        value = spec
        for part in unquote(ref[2:]).split("/"):
            value = (
                value.get(part.replace("~1", "/").replace("~0", "~"))
                if isinstance(value, dict)
                else None
            )
    return value if isinstance(value, dict) else None


def types(schema):
    value = schema.get("type", ["array", "boolean", "integer", "null", "number", "object", "string"])
    result = set(value if isinstance(value, list) else [value])
    if schema.get("nullable"):
        result.add("null")
    if "number" in result:
        result.add("integer")
    return result


def enum(schema):
    return {json.dumps(v, sort_keys=True, ensure_ascii=False) for v in schema.get("enum", [])}


def operations(spec):
    return {
        method.upper() + " " + path: (item, item[method])
        for path, item in path_items(spec)
        for method in METHODS
        if method in item
    }


def compatibility_warnings(before, after):
    if before == after:
        return []
    messages = []
    remaining = 10000

    def compare(left, right, field, output, ancestors):
        nonlocal remaining
        old, new = resolved(before, left), resolved(after, right)
        if old is None or new is None:
            messages.append(f"{op} の要確認：{field}（参照またはスキーマを解決できません）")
            return
        pair = (id(old), id(new))
        if pair in ancestors:
            return
        if remaining <= 0 or len(ancestors) >= 64:
            if remaining >= 0:
                messages.append(f"{op} の要確認：{field}（比較上限）")
            remaining = -1
            return
        remaining -= 1
        ancestors = ancestors | {pair}
        source, target = (new, old) if output else (old, new)
        if types(source) - types(target):
            messages.append(f"{op} の型変更：{field}")
        if "enum" in target and ("enum" not in source or enum(source) - enum(target)):
            reason = "応答enumの拡大" if output else "入力enumの縮小"
            messages.append(f"{op} の{reason}：{field}")
        for name in sorted(set(target.get("required", [])) - set(source.get("required", []))):
            reason = "必須応答項目の保証終了" if output else "必須入力追加"
            messages.append(f"{op} の{reason}：{field}.{name}")
        props, next_props = old.get("properties", {}), new.get("properties", {})
        for name in sorted(props.keys() & next_props.keys()):
            compare(props[name], next_props[name], field + "." + name, output, ancestors)
        if "items" in old or "items" in new:
            compare(old.get("items", {}), new.get("items", {}), field + "[]", output, ancestors)
        unknown = (old.keys() | new.keys()) - SUPPORTED - INFORMATION
        for key in sorted(unknown):
            if old.get(key) != new.get(key) or (
                before.get("components") != after.get("components")
                and '"$ref"' in json.dumps(old.get(key))
            ):
                messages.append(f"{op} の要確認：{field}（{key}）")

    def content(left, right, prefix, output):
        old, new = resolved(before, left), resolved(after, right)
        if old is None or new is None:
            messages.append(f"{op} の要確認：{prefix or '本文'}（参照を解決できません）")
            return
        if not output and new.get("required") and not old.get("required"):
            messages.append(f"{op} の必須入力追加：本文")
        media, later = old.get("content", {}), new.get("content", {})
        for name in sorted(media.keys() - later.keys()):
            messages.append(f"{op} のメディア型削除：{prefix}{name}")
        for name in sorted(media.keys() & later.keys()):
            compare(
                media[name].get("schema", {}),
                later[name].get("schema", {}),
                prefix + name,
                output,
                set(),
            )

    def parameters(spec, item, operation):
        params = {}
        for raw in [*item.get("parameters", []), *operation.get("parameters", [])]:
            param = resolved(spec, raw)
            if param is None:
                messages.append(f"{op} の要確認：パラメーター参照")
            elif "name" in param:
                params[(param["in"], param["name"])] = param
        return params

    previous, current = operations(before), operations(after)
    messages.extend(op + " の削除" for op in sorted(previous.keys() - current.keys()))
    for path in sorted(before.get("paths", {}).keys() | after.get("paths", {}).keys()):
        for spec in (before, after):
            if path in spec["paths"] and resolved(spec, spec["paths"][path]) is None:
                messages.append(f"{path} の要確認：操作の参照")
                break
    for op in sorted(previous.keys() & current.keys()):
        item, old = previous[op]
        next_item, new = current[op]
        params, later = parameters(before, item, old), parameters(after, next_item, new)
        for key, param in sorted(later.items()):
            field = ".".join(key)
            prior = params.get(key, {})
            if param.get("required") and not prior.get("required"):
                messages.append(f"{op} の必須入力追加：{field}")
            if key in params:
                compare(prior.get("schema", {}), param.get("schema", {}), field, False, set())
        content(old.get("requestBody", {}), new.get("requestBody", {}), "", False)
        old_responses, new_responses = old.get("responses", {}), new.get("responses", {})
        for status in sorted(old_responses):
            if not str(status).startswith("2"):
                continue
            if status not in new_responses:
                messages.append(f"{op} の成功応答削除：{status}")
            else:
                content(old_responses[status], new_responses[status], f"応答{status}.", True)
    return list(dict.fromkeys(messages))
