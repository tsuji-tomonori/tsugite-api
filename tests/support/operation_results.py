"""読取結果の列を公開契約と照合し、一覧の識別子の重複と件数を値を残さず測定する。"""

import json


def projection(document, route, response):
    """本文の検査は既存のHTTP契約と併用する。SQLの読取列と利用者に実際に返す列を分ける。"""
    method, path = route.split(" ", 1)
    operation = document["paths"].get(path, {}).get(method.lower())
    if not operation or not 200 <= response.status_code < 300:
        return None
    media = response.headers.get("content-type", "").partition(";")[0]
    if media == "application/x-ndjson":
        rows = [json.loads(line) for line in response.content.splitlines()]
        if any("limit_kind" in row for row in rows):
            raise ValueError(f"{route} 内部制限種別を出力しています")
        keys = [r["request_id"] for r in rows]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{route} 同一要求の重複出力")
        return dict(format=media, rows=len(rows), identities=len(keys), columns=[])
    if media != "application/json" or not response.content:
        return dict(format=media or "empty", rows=0, identities=0, columns=[])
    spec = operation["responses"][str(response.status_code)]
    schema = spec["content"][media]["schema"]
    body = response.json()
    columns = set()
    rows = identities = 0

    def properties(model):
        if "$ref" in model:
            model = document["components"]["schemas"][model["$ref"].split("/")[-1]]
        return model.get("properties", {})

    def inspect(value, model):
        nonlocal rows, identities
        if isinstance(value, list):
            rows += len(value)
            fields = properties(model.get("items", {}))
            for item in value:
                check_fields(item, fields)
            for key in ("id", "inquiry_id"):
                if key in fields and value and all(isinstance(r.get(key), str) for r in value):
                    ids = [r[key] for r in value]
                    if len(set(ids)) != len(ids):
                        raise ValueError(f"{route} {key} が重複しています")
                    identities += len(ids)
                    break
        elif isinstance(value, dict):
            fields = properties(model)
            check_fields(value, fields)
            for key, field in fields.items():
                if isinstance(value.get(key), list):
                    inspect(value[key], field)

    def check_fields(row, fields):
        if fields and isinstance(row, dict):
            if set(row) - fields.keys():
                raise ValueError(f"{route} 公開仕様にない列を出力しています")
            columns.update(fields.keys() & row.keys())

    inspect(body, schema)
    return dict(format=media, rows=rows, identities=identities, columns=sorted(columns))
