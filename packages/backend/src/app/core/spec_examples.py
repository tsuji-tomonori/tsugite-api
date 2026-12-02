"""APIの呼び出しに使用する入力例をOpenAPIのリクエストスキーマと照合する。"""

from urllib.parse import unquote

from app.core.openapi import path_items
from fastapi import HTTPException
from openapi_schema_validator import OAS30WriteValidator, OAS31Validator, OAS32Validator
from referencing import Registry


def resolved(spec, node):
    seen = set()
    while isinstance(node, dict) and "$ref" in node:
        ref = node["$ref"]
        if ref in seen:
            raise HTTPException(422, f"{ref}：入力例の参照が循環しています。")
        seen.add(ref)
        node = spec
        for part in unquote(ref[2:]).split("/"):
            node = node[
                int(part) if isinstance(node, list) else part.replace("~1", "/").replace("~0", "~")
            ]
    return node


def input_examples(spec, field):
    if "example" in field:
        yield field["example"]
    elif field.get("examples"):
        for entry in field["examples"].values():
            example = resolved(spec, entry)
            if "value" in example:
                yield example["value"]
    else:
        schema = resolved(spec, field.get("schema", {}))
        if isinstance(schema, dict):
            if "example" in schema:
                yield schema["example"]
            else:
                yield from schema.get("examples", [])


def validate_input(spec, validator, field, location, *, parameter=False):
    seen = False
    for value in input_examples(spec, field):
        seen = True
        if parameter and (value is None or value == ""):
            raise HTTPException(422, f"{location}：入力欄に設定できる空でない入力例を指定してください。")
        error = next(validator.evolve(schema=field.get("schema", {})).iter_errors(value), None)
        if error is not None:
            raise HTTPException(
                422, f"{location}：入力例がスキーマに合いません。{error.json_path} {error.message[:180]}"
            )
    if not seen:
        raise HTTPException(
            422, f"{location}：呼び出しに使う入力例を example または examples に指定してください。"
        )


def check_examples(spec):
    version = spec["openapi"].split(".")[1]
    cls = {"0": OAS30WriteValidator, "1": OAS31Validator, "2": OAS32Validator}[version]
    validator = cls(spec, registry=Registry(), format_checker=cls.FORMAT_CHECKER)
    for path, item in path_items(spec):
        for method in ("get", "post", "put", "patch", "delete", "head", "options", "trace", "query"):
            if method not in item:
                continue
            operation = item[method]
            location = f"{method.upper()} {path}"
            params = {}
            for raw in [*item.get("parameters", []), *operation.get("parameters", [])]:
                param = resolved(spec, raw)
                params[param["in"], param["name"]] = param
            for (where, name), param in params.items():
                if where in ("path", "query"):
                    field = next(iter(param["content"].values())) if "content" in param else param
                    validate_input(
                        spec, validator, field, f"{location} / {where} / {name}", parameter=True
                    )
            body = resolved(spec, operation.get("requestBody", {}))
            for media, field in body.get("content", {}).items():
                validate_input(spec, validator, field, f"{location} / requestBody / {media}")
