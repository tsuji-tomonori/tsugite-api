"""配布するソースを列挙し、インポート時の別名を解決する。"""

import ast
from functools import cache

from .project import ROOT, project_files


@cache
def modules(area="packages"):
    root = ROOT / area
    paths = project_files(root, ".py") if root.is_dir() else [root]
    return {
        p.relative_to(ROOT): ast.parse(p.read_bytes(), filename=str(p))
        for p in paths
        if "src" in p.relative_to(ROOT).parts and "tests" not in p.relative_to(ROOT).parts
    }


def calls(tree):
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            aliases.update({a.asname: a.name for a in node.names if a.asname})
        elif isinstance(node, ast.ImportFrom) and node.module:
            aliases.update({a.asname or a.name: f"{node.module}.{a.name}" for a in node.names})
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            prefix, dot, tail = ast.unparse(node.func).partition(".")
            yield aliases.get(prefix, prefix) + dot + tail, node


def require_clean(violations, action):
    locations = [f"{p}:{line}" for p, line in violations]
    assert not locations, action + "\n" + "\n".join(locations)


def keyword(call, name):
    return next((k.value for k in call.keywords if k.arg == name), None)


def routed_functions(tree):
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
            isinstance(d, ast.Call)
            and isinstance(d.func, ast.Attribute)
            and d.func.attr in {"get", "post", "put", "patch", "delete"}
            for d in node.decorator_list
        ):
            yield node


API = "packages/backend/src/app/apis"
