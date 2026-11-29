"""受入テストで実際に通った検査とHTTP応答を、そのケースのJUnitに記録する。"""

import ast
import inspect
import json
import re
import shlex
import sys
from collections import Counter
from contextlib import contextmanager
from functools import cache
from pathlib import Path
from urllib.parse import quote_plus

import pytest


@cache
def command_cases(root: Path) -> set[str]:
    prefix = "- 受入テスト "
    return {
        line[len(prefix) :].partition("　必須条件 ")[0].strip("`")
        for path in (root / "docs/requirements/items").rglob("*.md")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith(prefix) and " / " not in line
    }


@cache
def check_lines(path: Path) -> dict[int, str]:
    lines = {}
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node, ast.Assert):
            lines[node.lineno] = "検査式　" + ast.unparse(node.test)
        elif isinstance(node, ast.With):
            for entry in node.items:
                expr = entry.context_expr
                if isinstance(expr, ast.Call) and ast.unparse(expr.func) == "pytest.raises":
                    lines[node.lineno] = "期待した例外　" + ast.unparse(expr)
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            call = node.value
            if ast.unparse(call.func) == "subprocess.run" and any(
                k.arg == "check" and isinstance(k.value, ast.Constant) and k.value.value is True
                for k in call.keywords
            ):
                lines[node.lineno] = "子プロセスが正常終了　" + ast.unparse(call.args[0])
    return lines


def curl_exchange(request, response, variables):
    def variable(label, value):
        values = variables.setdefault(label, {})
        if value not in values:
            suffix = "" if not values else f"_{len(values) + 1}"
            values[value] = label + suffix
        return '"${' + values[value] + '}"'

    origin = str(request.url.copy_with(path="/", query=None, fragment=None))
    url = variable("BASE_URL", origin) + shlex.quote(request.url.raw_path.split(b"?")[0].decode())
    args = ["curl -sS -o /dev/null -w 'HTTP %{http_code}\\n'", "-X", shlex.quote(request.method)]
    for index, (name, value) in enumerate(request.url.params.multi_items()):
        prefix = ("?" if index == 0 else "&") + quote_plus(name) + "="
        identifier = name == "request_id" and re.fullmatch(r"[a-fA-F0-9-]{32,36}", value)
        if identifier or name in {"limit", "offset", "published", "revision", "environment", "project"}:
            url += shlex.quote(prefix + quote_plus(value))
        else:
            url += shlex.quote(prefix) + variable("ENCODED_QUERY_VALUE", value)
    for name, value in request.headers.multi_items():
        if name == "accept" and value == "*/*":
            continue
        if name in {"host", "connection", "content-length", "accept-encoding", "user-agent"}:
            continue
        if name in {"accept", "content-type"} and value in {
            "application/json",
            "application/x-www-form-urlencoded",
            "application/problem+json",
        }:
            header = shlex.quote(f"{name}: {value}")
        elif name == "authorization" and value.startswith("Bearer "):
            header = "'Authorization: Bearer '" + variable("ACCESS_TOKEN", value)
        else:
            header = shlex.quote(name + ": ") + variable(
                "HEADER_" + re.sub(r"\W", "_", name.upper()), value
            )
        args.extend(["-H", header])
    try:
        body = request.content
    except RuntimeError:
        body = None
    if body != b"":
        data = "@" + variable("REQUEST_BODY_FILE", body)
        if body and request.headers.get("content-type") == "application/json":
            try:
                fields = json.loads(body)
            except ValueError:
                fields = None
            if isinstance(fields, dict) and fields.keys() <= {
                "action",
                "approved",
                "environment",
                "project",
                "reason",
                "revision",
                "terms_accepted",
            }:
                data = shlex.quote(json.dumps(fields, ensure_ascii=False, separators=(",", ":")))
        args.extend(["--data-binary", data])
    args.append(url)
    return json.dumps([" ".join(args), f"HTTP {response.status_code}"], ensure_ascii=False)


@contextmanager
def capture_http(item):
    try:
        import httpx
    except ImportError:
        yield
        return
    variables = {}
    calls = []
    sync_send = httpx.Client._send_single_request
    async_send = httpx.AsyncClient._send_single_request

    def send(client, request):
        response = sync_send(client, request)
        calls.append(curl_exchange(request, response, variables))
        return response

    async def send_async(client, request):
        response = await async_send(client, request)
        calls.append(curl_exchange(request, response, variables))
        return response

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(httpx.Client, "_send_single_request", send)
        patch.setattr(httpx.AsyncClient, "_send_single_request", send_async)
        try:
            yield
        finally:
            if calls:
                item.user_properties.append(("http_count", str(len(calls))))
                item.user_properties.extend(("http_exchange", call) for call in calls)


@contextmanager
def observe(item):
    observed = Counter()
    expected = check_lines(item.path)
    code = inspect.unwrap(item.obj).__code__
    monitor = sys.monitoring
    tool = next(i for i in (3, 4, 1, 0, 5, 2) if monitor.get_tool(i) is None)

    def line_event(_code, lineno):
        if lineno in expected:
            frame = sys._getframe(1)
            statement = expected[lineno]
            operands = []
            for name in dict.fromkeys(re.findall(r"\b[A-Za-z_]\w*\b", statement)):
                value = frame.f_locals.get(name)
                if type(value) in (bool, int, float):
                    operands.append(f"{name}={value}")
                elif type(value) in (dict, list, tuple, set):
                    operands.append(f"len({name})={len(value)}")
            detail = "　実測 " + ", ".join(operands) if operands else ""
            observed[f"L{lineno} {statement}{detail}"] += 1

    monitor.use_tool_id(tool, "requirement-evidence")
    try:
        monitor.register_callback(tool, monitor.events.LINE, line_event)
        monitor.set_local_events(tool, code, monitor.events.LINE)
        with capture_http(item):
            yield
    finally:
        monitor.set_local_events(tool, code, 0)
        monitor.register_callback(tool, monitor.events.LINE, None)
        monitor.free_tool_id(tool)
        for value, count in observed.items():
            item.user_properties.append(
                ("observation", value if count == 1 else f"{value}（{count}回）")
            )


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    if item.nodeid.split("[", 1)[0] not in command_cases(item.config.rootpath):
        return (yield)
    with observe(item):
        return (yield)
