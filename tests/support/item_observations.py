"""受入テストとその補助関数で実行したアサーションをケース別に記録する。"""

import ast
import dis
import sys
from collections import Counter
from functools import cache
from pathlib import Path

import pytest


@cache
def acceptance_cases() -> set[str]:
    from packages.tools.design.requirement_model import REQUIREMENTS

    return {
        line.split("`")[1]
        for requirement in REQUIREMENTS
        for line in requirement.acceptance.splitlines()
        if line.startswith("- 受入テスト ")
    }


@cache
def check_lines(filename: str):
    conditions = []
    for node in ast.walk(ast.parse(Path(filename).read_bytes())):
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
    for node, expression, operands in check_lines(code.co_filename):
        for instruction in instructions:
            pos = instruction.positions
            if pos.lineno is None or pos.col_offset is None or pos.end_lineno is None:
                continue
            if (
                (node.lineno, node.col_offset) <= (pos.lineno, pos.col_offset)
                and (pos.end_lineno, pos.end_col_offset) <= (node.end_lineno, node.end_col_offset)
                and instruction.opname not in {"RESUME", "NOP", "EXTENDED_ARG"}
            ):
                checks[instruction.offset] = expression, operands
                break
    return checks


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
    if item.nodeid.partition("[")[0] not in acceptance_cases():
        return (yield)

    observed = Counter()
    path = str(item.path)
    support = str(item.config.rootpath / "tests/support") + "/"
    monitor = sys.monitoring
    tool = next(i for i in (3, 4, 1, 0, 5, 2) if monitor.get_tool(i) is None)
    traced = set()

    def start(code, offset):
        if (
            code.co_filename == path or code.co_filename.startswith(support)
        ) and not code.co_name.startswith("<"):
            if check_offsets(code):
                monitor.set_local_events(tool, code, monitor.events.INSTRUCTION)
                traced.add(code)
        return monitor.DISABLE

    def instruction_event(code, offset):
        condition = check_offsets(code).get(offset)
        if condition is None:
            return monitor.DISABLE
        expression, operands = condition
        observed[expression, numeric_operands(operands, sys._getframe(1).f_locals)] += 1

    monitor.use_tool_id(tool, "requirement-evidence")
    try:
        monitor.register_callback(tool, monitor.events.PY_START, start)
        monitor.register_callback(tool, monitor.events.INSTRUCTION, instruction_event)
        monitor.set_events(tool, monitor.events.PY_START)
        return (yield)
    finally:
        monitor.set_events(tool, 0)
        for code in traced:
            monitor.set_local_events(tool, code, 0)
        monitor.free_tool_id(tool)
        for (expression, values), count in observed.items():
            item.user_properties.append(("assertion", f"{expression}\t{values}\t{count}"))
