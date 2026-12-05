"""公開中の商品から正規の呼び出し経路を使うPythonクライアントを生成する。"""

from __future__ import annotations

import hashlib
import keyword
import re
from typing import Any
from urllib.parse import quote, unquote

from content.openapi_fields import parameters, resolve

CLIENT = '''"""継手APIの商品クライアント。httpxを使用する。"""

from collections.abc import Mapping
from typing import Literal
from urllib.parse import quote

import httpx


def _segment(value: str) -> str:
    if not value or value in (".", "..") or "/" in value or chr(92) in value:
        raise ValueError("パスの値が無効です")
    return quote(value, safe="")


class Client:
    def __init__(
        self, http: httpx.Client, environment: Literal["sandbox", "staging", "production"],
        project: str, bearer_token: str,
    ) -> None:
        self._http = http
        self._prefix = "/api/invoke/" + "/".join(map(_segment, (PRODUCT, environment, project)))
        self._authorization = "Bearer " + bearer_token
'''


def identifier(value: str) -> str:
    """OpenAPIの操作名をPython識別子に変換する。"""
    name = re.sub("[^a-z0-9]+", "_", value.lower()).strip("_") or "value"
    return "p_" + name if name[0].isdigit() or keyword.iskeyword(name) else name


def generate(asset: dict[str, Any]) -> str:
    """公開版番号と許可された操作だけをコードに含める。"""
    if not asset.get("published") or not asset.get("releases"):
        raise ValueError("公開版がありません")
    release = max(asset["releases"], key=lambda row: row["number"])
    spec = asset["spec"]
    slug = asset.get("slug") or asset["id"]
    lines = [CLIENT]
    names: set[str] = set()
    allowed = asset.get("allowed_operations")
    for path, raw in sorted(spec["paths"].items()):
        item = resolve(spec, raw)
        if not isinstance(item, dict) or not path.startswith("/"):
            continue
        if any(
            unquote(part) in (".", "..") or "/" in unquote(part) or chr(92) in unquote(part)
            for part in path.split("/")
        ):
            continue
        for method in ("get", "post", "put", "patch", "delete"):
            key = method.upper() + " " + path
            if method not in item or (allowed is not None and key not in allowed):
                continue
            operation = item[method]
            name = identifier(method + "_" + path)
            while name in names:
                name += "_" + hashlib.sha256(key.encode()).hexdigest()[:8]
            names.add(name)
            types = {
                param["name"]: resolve(spec, param.get("schema", {}))
                for param in parameters(spec, item, operation)
                if param.get("in") == "path"
            }
            args = []
            fragments = []
            seen: dict[str, str] = {}
            for i, part in enumerate(re.split(r"\{([^{}]+)\}", path)):
                if i % 2 == 0:
                    if part:
                        fragments.append(repr(quote(part, safe="/-._~%")))
                    continue
                if part not in seen:
                    arg = "path_" + identifier(part)
                    while arg in seen.values():
                        arg += "_"
                    seen[part] = arg
                    schema = types.get(part)
                    kind = schema.get("type") if isinstance(schema, dict) else None
                    annotation = {"integer": "int", "number": "float"}.get(str(kind), "str")
                    args.append(f"{arg}: {annotation}")
                fragments.append(f"_segment(str({seen[part]}))")
            args.extend(["query: Mapping[str, str] | None = None", "body: object = None"])
            lines.extend(
                [
                    "",
                    f"    def {name}(self, *, " + ", ".join(args) + ") -> httpx.Response:",
                    "        return self._http.request(",
                    f"            {method.upper()!r}, self._prefix + " + " + ".join(fragments) + ",",
                    '            params=query, json=body, headers={"Authorization": self._authorization},',
                    "            follow_redirects=False,",
                    "        )",
                ]
            )
    lines.extend(
        [
            "",
            "",
            f"PRODUCT = {slug!r}",
            f"RELEASE = {release['number']!r}",
            f"API_VERSION = {release['api_version']!r}",
            "",
        ]
    )
    return "\n".join(lines)
