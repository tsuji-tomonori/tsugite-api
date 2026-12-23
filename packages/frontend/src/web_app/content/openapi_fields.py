"""OpenAPIの参照とパラメーターを解決する。"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import unquote


def resolve(spec: dict[str, Any], node: Any) -> Any:
    """ローカル参照を循環せずに解決する。"""
    seen = set()
    while isinstance(node, dict) and isinstance(node.get("$ref"), str):
        ref = node["$ref"]
        if not ref.startswith("#/") or ref in seen:
            break
        seen.add(ref)
        target = spec
        for part in unquote(ref[2:]).split("/"):
            name = part.replace("~1", "/").replace("~0", "~")
            if not isinstance(target, dict) or name not in target:
                return node
            target = target[name]
        node = target
    return node


def parameters(
    spec: dict[str, Any], item: dict[str, Any], operation: dict[str, Any]
) -> list[dict[str, Any]]:
    """パスと操作のパラメーターを統合する。"""
    merged = {}
    for source in (item, operation):
        for raw in source.get("parameters", []):
            param = resolve(spec, raw)
            if isinstance(param, dict) and "name" in param and "in" in param:
                merged[(param["in"], param["name"])] = param
    return list(merged.values())


def definition_summary(spec: dict[str, Any], converted: bool, filename: str) -> str:
    """検証済み仕様から操作と明示的なパス・クエリ例のみを取り出す。"""
    operations = []
    for path, raw in spec.get("paths", {}).items():
        item = resolve(spec, raw)
        if not path.startswith("/") or not isinstance(item, dict):
            continue
        for method in ("get", "post", "put", "patch", "delete", "head", "options", "trace", "query"):
            operation = item.get(method)
            if not isinstance(operation, dict):
                continue
            lines = [f"{method.upper()} {path}"]
            for param in parameters(spec, item, operation):
                if param["in"] not in ("path", "query"):
                    continue
                content = param.get("content", {})
                field = next(iter(content.values())) if content else param
                values = explicit_parameter_values(spec, field)
                if values:
                    sample = json.dumps(values[0], ensure_ascii=False)
                    shown = sample if len(sample) <= 120 else sample[:120] + "…"
                    lines.append(f"入力例（{param['in']} {param['name']}）：{shown}")
            operations.append("\n".join(lines))
    maximum_shown = 20
    count = len(operations)
    heading = f"操作 {count} 件"
    if count > maximum_shown:
        heading += f"（先頭 {maximum_shown} 件を表示）"
    summary = [f"OpenAPI {spec['openapi']}", heading]
    if filename:
        summary.insert(0, filename)
    if converted:
        summary.append("編集用YAMLに変換しました。")
    return "\n".join(summary + operations[:maximum_shown])


def explicit_parameter_values(spec: dict[str, Any], field: dict[str, Any]) -> list[Any]:
    """明記された例だけを優先順に返し、既定値や推定値を含めない。"""
    if "example" in field:
        return [field["example"]]
    if field.get("examples"):
        resolved = (resolve(spec, raw) for raw in field["examples"].values())
        return [
            example["value"] for example in resolved if isinstance(example, dict) and "value" in example
        ]
    schema = resolve(spec, field.get("schema", {}))
    if not isinstance(schema, dict):
        return []
    return [schema["example"]] if "example" in schema else list(schema.get("examples", ()))
