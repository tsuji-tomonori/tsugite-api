"""Python正本の形式ケースを副作用なしに読み取る。"""

import ast
import json
from collections.abc import Callable
from pathlib import Path

FORMAL_CASE_MODEL = Path("packages/tools/design/formal_case_model.py")
LEGACY_CASE_MODELS = (Path("tests/formal/cases.py"), Path("tests/formal/cases.json"))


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
        raise ValueError("形式ケースのPython正本にはCASESを1件定義してください")
    cases = ast.literal_eval(values[0])
    if not isinstance(cases, dict):
        raise ValueError("CASESは辞書で定義してください")
    return cases


def read_histories(git: Callable[..., str], revision: str) -> dict:
    for model in (FORMAL_CASE_MODEL, *LEGACY_CASE_MODELS):
        path = model.as_posix()
        if git("ls-tree", "--name-only", revision, "--", path):
            source = git("show", f"{revision}:{path}")
            return python_histories(source) if model.suffix == ".py" else json.loads(source)
    return {}
