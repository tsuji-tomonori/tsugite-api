"""Python正本の形式ケースを副作用なしに読み取る。"""

import ast
import json
from collections.abc import Callable
from pathlib import Path


def python_histories(source: str) -> dict:
    tree = ast.parse(source)
    values: list[ast.expr] = []
    for node in tree.body:
        if (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "CASES"
            and node.value is not None
        ):
            values.append(node.value)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "CASES" for target in node.targets
        ):
            values.append(node.value)
    if len(values) != 1:
        raise ValueError("cases.pyにはCASESを1件定義してください")
    cases = ast.literal_eval(values[0])
    if not isinstance(cases, dict):
        raise ValueError("CASESは辞書で定義してください")
    return cases


def read_histories(git: Callable[..., str], formal: Path, revision: str) -> dict:
    for name in ("cases.py", "cases.json"):
        path = (formal / name).as_posix()
        if git("ls-tree", "--name-only", revision, "--", path):
            source = git("show", f"{revision}:{path}")
            return python_histories(source) if name.endswith(".py") else json.loads(source)
    return {}
