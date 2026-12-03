"""商品更新と事前確認に共通する利用権の終了範囲と仕様差分を求める。"""

from urllib.parse import unquote

from app.core.diagnostics import asset_object
from app.core.offers import configured
from app.core.openapi import path_items
from app.core.releases import entries
from app.schemas.catalog.offers import Offer


def edit_scope(row, data):
    structural = (asset_object(row, "spec"), asset_object(row, "targets"), row.base_path or "") != (
        data.spec,
        data.targets,
        data.base_path,
    )
    previous = configured(row)
    offers = data.model_dump(exclude_none=True).get("offers")
    if offers is None:
        offers = {env: rule for env, rule in previous.items() if env in data.targets}
    inherited = Offer.model_validate({"route": "legacy"}).model_dump(exclude_none=True)
    changed = {
        env
        for env in previous.keys() | offers.keys()
        if previous.get(env, inherited) != offers.get(env, inherited)
    }
    return structural, changed, offers


def resolve(spec, obj):
    seen = set()
    while isinstance(obj, dict) and "$ref" in obj:
        ref = obj["$ref"]
        if ref in seen or not ref.startswith("#/"):
            return {}
        seen.add(ref)
        obj = spec
        for part in unquote(ref[2:]).split("/"):
            obj = (
                obj.get(part.replace("~1", "/").replace("~0", "~"), {}) if isinstance(obj, dict) else {}
            )
    return obj if isinstance(obj, dict) else {}


def required_inputs(spec):
    remaining = 10000
    limited = False

    def schema_fields(schema, prefix, seen, result):
        nonlocal remaining, limited
        if remaining <= 0 or len(seen) >= 64:
            limited = True
            return
        remaining -= 1
        schema = resolve(spec, schema)
        if id(schema) in seen:
            return
        ancestors = seen | {id(schema)}
        for name in schema.get("required", []):
            result.add(prefix + "." + name)
        for name, child in schema.get("properties", {}).items():
            schema_fields(child, prefix + "." + name, ancestors, result)
        for child in schema.get("allOf", []):
            schema_fields(child, prefix, ancestors, result)
        if "items" in schema:
            schema_fields(schema["items"], prefix + "[]", ancestors, result)

    operations = {}
    for path, item in path_items(spec):
        for method in ("get", "post", "put", "patch", "delete", "head", "options", "trace"):
            if method not in item:
                continue
            operation = item[method]
            parameters = {}
            for param in [*item.get("parameters", []), *operation.get("parameters", [])]:
                param = resolve(spec, param)
                if "name" in param:
                    parameters[(param["in"], param["name"])] = param
            fields = {
                f"{kind}.{name}" for (kind, name), param in parameters.items() if param.get("required")
            }
            body = resolve(spec, operation.get("requestBody", {}))
            if body.get("required"):
                fields.add("本文")
            for media, definition in body.get("content", {}).items():
                schema_fields(definition.get("schema", {}), media, set(), fields)
            operations[method.upper() + " " + path] = fields
    return operations, limited


def definition_changes(before, after):
    old, new = entries(before), entries(after)
    previous, old_limit = required_inputs(before)
    current, new_limit = required_inputs(after)
    warnings = [op + " の削除" for op in sorted(previous.keys() - current.keys())]
    for op in sorted(previous.keys() & current.keys()):
        warnings.extend(op + " の必須入力追加：" + field for field in sorted(current[op] - previous[op]))
    if old_limit or new_limit:
        warnings.append("参照が多い、または深い定義のため、必須入力の一部を自動比較できません。")
    for spec, manifest in ((before, old), (after, new)):
        manifest.update(
            {key: value for key, value in spec.items() if key not in ("paths", "components")}
        )
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": sorted(key for key in old.keys() & new.keys() if old[key] != new[key]),
        "warnings": warnings,
        "definition_changed": before != after,
    }
