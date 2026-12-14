"""受入テストとその補助関数で実行したアサーションをケース別に記録する。"""

import ast
import dis
import json
import sys
from collections import Counter
from functools import cache
from pathlib import Path
from weakref import WeakKeyDictionary

import pytest

STEP_OBSERVER = pytest.StashKey()


@cache
def acceptance_cases(root: Path) -> set[str]:
    return {
        line.split("`")[1]
        for path in (root / "docs/requirements/items").rglob("*.md")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("- 受入テスト ")
    }


@cache
def syntax(filename):
    return ast.parse(Path(filename).read_bytes())


@cache
def request_call(code, offset):
    position = next((op.positions for op in dis.get_instructions(code) if op.offset == offset), None)
    for call in ast.walk(syntax(code.co_filename)):
        if isinstance(call, ast.Call) and position == (
            call.lineno,
            call.end_lineno,
            call.col_offset,
            call.end_col_offset,
        ):
            return ast.unparse(call)
    return f"{code.co_name} ({Path(code.co_filename).name}:{position.lineno if position else code.co_firstlineno})"


@cache
def check_lines(filename: str):
    conditions = []
    for node in ast.walk(syntax(filename)):
        if isinstance(node, ast.Assert):
            expr = node.test
        elif isinstance(node, ast.With):
            for entry in node.items:
                call = entry.context_expr
                if isinstance(call, ast.Call) and ast.unparse(call.func) == "pytest.raises":
                    conditions.append((call, ast.unparse(call), ()))
            continue
        elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            expr = node.value
            if not isinstance(expr.func, ast.Attribute):
                continue
            target = expr.func.value
            if not (
                expr.func.attr.startswith("assert_")
                or isinstance(target, ast.Call)
                and ast.unparse(target.func) == "expect"
            ):
                continue
        else:
            continue
        operands = (expr.left, *expr.comparators) if isinstance(expr, ast.Compare) else (expr,)
        conditions.append((node, ast.unparse(expr), operands))
    return conditions


@cache
def check_offsets(code):
    instructions = list(dis.get_instructions(code))
    checks = {}
    reads = {}
    calls = {}
    for node, expression, operands in check_lines(code.co_filename):
        first = True
        for instruction in instructions:
            pos = instruction.positions
            if pos.lineno is None or pos.col_offset is None or pos.end_lineno is None:
                continue
            if (
                (node.lineno, node.col_offset) <= (pos.lineno, pos.col_offset)
                and (pos.end_lineno, pos.end_col_offset) <= (node.end_lineno, node.end_col_offset)
                and instruction.opname not in {"RESUME", "NOP", "EXTENDED_ARG"}
            ):
                if first:
                    checks[instruction.offset] = expression, operands
                    first = False
                if instruction.opname.startswith("LOAD_FAST"):
                    names = instruction.argval
                    reads[instruction.offset] = (
                        expression,
                        names if isinstance(names, tuple) else (names,),
                    )
                if instruction.opname.startswith("CALL"):
                    calls[instruction.offset] = expression
    return checks, reads, calls


def numeric_operands(operands, local):
    values = []
    for operand in operands:
        if isinstance(operand, ast.Name):
            value = local.get(operand.id)
        elif isinstance(operand, ast.Subscript) and isinstance(operand.value, ast.Name):
            container = local.get(operand.value.id)
            key = operand.slice
            if (
                not isinstance(container, dict)
                or not isinstance(key, ast.Constant)
                or not isinstance(key.value, str)
            ):
                continue
            value = dict.get(container, key.value)
        elif (
            isinstance(operand, ast.Attribute)
            and operand.attr == "status_code"
            and isinstance(operand.value, ast.Name)
            and type(response := local.get(operand.value.id)).__module__ == "httpx"
        ):
            value = vars(response).get("status_code")
        else:
            continue
        if type(value) in (int, float, bool):
            values.append(f"{ast.unparse(operand)}={value}")
    return ", ".join(values)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    if item.nodeid.partition("[")[0] not in acceptance_cases(item.config.rootpath):
        return (yield)

    observed = Counter()
    path = str(item.path)
    support = str(item.config.rootpath / "tests/support") + "/"
    monitor = sys.monitoring
    tool = next(i for i in (3, 4, 1, 0, 5, 2) if monitor.get_tool(i) is None)
    traced = set()

    decoded = {}
    exchanges = {}
    variables = {}
    origins = WeakKeyDictionary()

    def record(response, expression):
        from tests.support.asserted_http import exchange

        if pair := exchange(response, variables):
            origin = origins.get(response, "HTTP応答オブジェクト")
            exchanges.setdefault((origin, *pair), {})[expression] = None

    def start(code, offset):
        if code.co_qualname in {
            "Client.send",
            "AsyncClient.send",
            "Response.json",
        } and code.co_filename.endswith(("/httpx/_models.py", "/httpx/_client.py")):
            monitor.set_local_events(tool, code, monitor.events.PY_RETURN)
            traced.add(code)
        elif (
            code.co_filename == path or code.co_filename.startswith(support)
        ) and not code.co_name.startswith("<"):
            if check_offsets(code)[0]:
                monitor.set_local_events(tool, code, monitor.events.INSTRUCTION)
                traced.add(code)
        return monitor.DISABLE

    def returned(code, offset, result):
        frame = sys._getframe(1)
        if code.co_qualname == "Response.json":
            response = frame.f_locals["self"]
            if isinstance(result, (list, dict)):
                pending = [result]
                while pending:
                    part = pending.pop()
                    decoded[id(part)] = (part, response)
                    children = part.values() if isinstance(part, dict) else part
                    pending.extend(v for v in children if isinstance(v, (list, dict)))
        else:
            response = result
        caller = frame.f_back
        while caller and not (
            caller.f_code.co_filename == path or caller.f_code.co_filename.startswith(support)
        ):
            caller = caller.f_back
        if caller and code.co_qualname != "Response.json":
            origins[response] = request_call(caller.f_code, caller.f_lasti)
        if caller and caller.f_code in traced:
            if expression := check_offsets(caller.f_code)[2].get(caller.f_lasti):
                record(response, expression)

    def instruction_event(code, offset):
        checks, reads, _ = check_offsets(code)
        if offset not in checks and offset not in reads:
            return monitor.DISABLE
        local = sys._getframe(1).f_locals
        if offset in checks:
            expression, operands = checks[offset]
            observed[expression, numeric_operands(operands, local)] += 1
            if observer := item.stash.get(STEP_OBSERVER, None):
                observer(sys._getframe(1), expression)
        if offset in reads:
            expression, names = reads[offset]
            for name in names:
                value = local.get(name)
                if type(value).__module__ == "httpx" and type(value).__name__ == "Response":
                    record(value, expression)
                elif source := decoded.get(id(value)):
                    record(source[1], expression)

    monitor.use_tool_id(tool, "requirement-evidence")
    try:
        monitor.register_callback(tool, monitor.events.PY_START, start)
        monitor.register_callback(tool, monitor.events.INSTRUCTION, instruction_event)
        monitor.register_callback(tool, monitor.events.PY_RETURN, returned)
        monitor.set_events(tool, monitor.events.PY_START)
        return (yield)
    finally:
        monitor.set_events(tool, 0)
        for code in traced:
            monitor.set_local_events(tool, code, 0)
        monitor.free_tool_id(tool)
        for (expression, values), count in observed.items():
            item.user_properties.append(("assertion", f"{expression}\t{values}\t{count}"))
        for pair, expressions in exchanges.items():
            item.user_properties.append(
                (
                    "asserted_http",
                    json.dumps([*pair, list(expressions)], ensure_ascii=False),
                )
            )
