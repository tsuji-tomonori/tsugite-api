"""受入テストで実際に通った検査とHTTP応答を、そのケースのJUnitに記録する。"""

import ast
import inspect
import logging
import shlex
import sys
from collections import Counter
from contextlib import contextmanager
from functools import cache
from pathlib import Path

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
            lines[node.lineno] = "成立　" + ast.unparse(node.test)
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


class HttpResults(logging.Handler):
    def __init__(self, observed):
        super().__init__()
        self.observed = observed

    def emit(self, record):
        # HTTPXの完了通知からメソッド・パス・ステータスだけを採る。
        args = record.args
        if record.msg == 'HTTP Request: %s %s "%s %d %s"' and isinstance(args, tuple) and len(args) == 5:
            self.observed[f"{args[0]} {args[1].path} → HTTP {args[3]}"] += 1


@contextmanager
def observe(item):
    observed = Counter()
    expected = check_lines(item.path)
    code = inspect.unwrap(item.obj).__code__
    monitor = sys.monitoring
    tool = next(i for i in (3, 4, 1, 0, 5, 2) if monitor.get_tool(i) is None)
    logger = logging.getLogger("httpx")
    handler = HttpResults(observed)
    level = logger.level

    def line_event(_code, lineno):
        if lineno in expected:
            observed[f"L{lineno} {expected[lineno]}"] += 1

    monitor.use_tool_id(tool, "requirement-evidence")
    try:
        monitor.register_callback(tool, monitor.events.LINE, line_event)
        monitor.set_local_events(tool, code, monitor.events.LINE)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        yield
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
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
    item.user_properties.append(("command", shlex.join(sys.orig_argv)))
    with observe(item):
        return (yield)
