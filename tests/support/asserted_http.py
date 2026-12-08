"""アサーションが使ったHTTP応答を再送せず、公開用の要求・応答へ変換する。"""

import json
import re
import shlex
from urllib.parse import quote_plus

from packages.tools.testing.evidence_mask import mask_text

SENSITIVE = re.compile(
    r"password|passwd|secret|token|assertion|cookie|authorization|api[_-]?key|private[_-]?key"
    r"|session[_-]?id|signature|^code$|^otp$|^pin$|^credential$",
    re.I,
)


def public_json(value):
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if SENSITIVE.search(key) else public_json(part)
            for key, part in value.items()
        }
    if isinstance(value, list):
        return [public_json(part) for part in value]
    return mask_text(value) if isinstance(value, str) else value


def exchange(response, variables):
    def variable(name, value):
        seen = variables.setdefault(name, {})
        return seen.setdefault(value, name if not seen else f"{name}_{len(seen) + 1}")

    request = vars(response).get("_request")
    if request is None:
        return None
    path = mask_text(request.url.raw_path.partition(b"?")[0].decode("ascii"))
    origin = str(request.url.copy_with(path="/", query=None, fragment=None))
    url = '"${' + variable("BASE_URL", origin) + '}"' + shlex.quote(path)
    for index, (key, value) in enumerate(request.url.params.multi_items()):
        url += shlex.quote(("?" if index == 0 else "&") + quote_plus(key) + "=")
        if SENSITIVE.search(key):
            url += '"${' + variable("ENCODED_QUERY_VALUE", value) + '}"'
        else:
            url += shlex.quote(quote_plus(mask_text(value)))
    command = ["curl", "-sS", "-i", "-X", shlex.quote(request.method)]
    for key, value in request.headers.multi_items():
        if key in {"host", "content-length", "connection", "user-agent", "accept-encoding"}:
            continue
        if key == "accept" and value == "*/*":
            continue
        if key in {"accept", "content-type"}:
            header = shlex.quote(f"{key}: {mask_text(value)}")
        else:
            name = variable(re.sub(r"[^A-Z0-9_]", "_", key.upper()), value)
            header = '"' + re.sub(r"[^a-zA-Z0-9_-]", "", key) + ": ${" + name + '}"'
        command.extend(["-H", header])
    raw = vars(request).get("_content")
    if raw != b"":
        data = '@"${' + variable("REQUEST_BODY_FILE", raw) + '}"'
        if raw and "json" in request.headers.get("content-type", "").lower():
            try:
                data = shlex.quote(json.dumps(public_json(json.loads(raw)), ensure_ascii=False))
            except ValueError:
                pass
        command.extend(["--data-binary", data])
    command.append(url)
    body = vars(response).get("_content")
    if body is None:
        content = "（ストリーム本文は未取得）"
    elif not body:
        content = "（本文なし）"
    elif "json" in response.headers.get("content-type", "").lower():
        try:
            content = json.dumps(public_json(json.loads(body)), ensure_ascii=False, indent=2)
        except ValueError:
            content = "（JSONとして読み取れない本文）"
    elif response.headers.get("content-type", "").lower().startswith("text/"):
        content = mask_text(response.text)
    else:
        content = f"（{response.headers.get('content-type', '形式不明')}、{len(body)} バイト）"
    return f"{request.method} {path}", " ".join(command), f"HTTP {response.status_code}", content
