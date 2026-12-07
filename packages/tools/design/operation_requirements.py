"""公開操作の契約と処理を比較し、変更した要件に対応する受入テストを求める。"""

import argparse
import ast
import hashlib
import inspect
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from typing import TYPE_CHECKING
from unittest.mock import patch

if TYPE_CHECKING or __package__:
    from .route_contract import hidden_contract
else:
    from route_contract import hidden_contract

ITEMS = Path("docs/requirements/items")


def linked_components(document, value):
    """操作が参照するスキーマを再帰参照も含めて一度ずつ集める。"""
    pending = [value]
    found = {}
    while pending:
        current = pending.pop()
        if isinstance(current, list):
            pending.extend(current)
        elif isinstance(current, dict):
            pending.extend(current.values())
            ref = current.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/") and ref not in found:
                target = document
                for token in ref[2:].split("/"):
                    target = target[token.replace("~1", "/").replace("~0", "~")]
                found[ref] = target
                pending.append(target)
    return found


def _function_node(function):
    target = inspect.unwrap(function)
    source = inspect.getsourcefile(target)
    if source is None:
        return None
    try:
        relative = Path(source).resolve().relative_to(Path.cwd().resolve())
    except ValueError:
        return None
    if {".venv", "site-packages"} & set(relative.parts):
        return None
    node = ast.parse(dedent(inspect.getsource(target))).body[0]
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    if ast.get_docstring(node, clean=False) is not None:
        node.body.pop(0)
    return target, node


def _resolved(expression, namespace):
    if isinstance(expression, ast.Name):
        return namespace.get(expression.id)
    if isinstance(expression, ast.Attribute):
        parent = _resolved(expression.value, namespace)
        if parent is not None:
            return inspect.getattr_static(parent, expression.attr, None)
    return None


def function_dependencies(function):
    """処理関数から直接・間接に呼ぶリポジトリ内の関数本体を集める。"""
    root = _function_node(function)
    if root is None:
        return []
    origin, _ = root
    pending = [origin]
    seen = {origin}
    found = []
    while pending:
        current = pending.pop()
        parsed = _function_node(current)
        if parsed is None:
            continue
        target, node = parsed
        closure = inspect.getclosurevars(target)
        namespace = {**target.__globals__, **closure.globals, **closure.nonlocals}
        for call in (part for part in ast.walk(node) if isinstance(part, ast.Call)):
            called = _resolved(call.func, namespace)
            if not inspect.isfunction(called):
                continue
            called = inspect.unwrap(called)
            dependency = _function_node(called)
            if called in seen or dependency is None:
                continue
            seen.add(called)
            pending.append(called)
            found.append(ast.dump(dependency[1]))
    return sorted(found)


def application_operations(scope, app):
    from fastapi.routing import APIRoute, iter_route_contexts

    document = app.openapi()
    operations = {}
    for route in iter_route_contexts(app.routes):
        if not isinstance(route.original_route, APIRoute):
            continue
        if route.endpoint is None or route.methods is None:
            raise ValueError("公開操作にエンドポイントとメソッドが必要です")
        handler = ast.parse(dedent(inspect.getsource(inspect.unwrap(route.endpoint)))).body[0]
        if not isinstance(handler, (ast.FunctionDef, ast.AsyncFunctionDef)):
            raise ValueError("公開操作の関数定義を取得できません")
        handler.decorator_list = []
        for method in route.methods:
            if route.include_in_schema:
                specification = document
            else:
                specification, _ = hidden_contract(route, method)
            path = specification["paths"][route.path_format]
            operation = path[method.lower()]
            identifier = (
                operation["operationId"] if route.include_in_schema else f"{method} {route.path}"
            )
            name = f"{scope}/{identifier}"
            if name in operations:
                raise ValueError(f"公開操作の識別子が重複しています: {name}")
            security = operation.get("security", specification.get("security", []))
            schemes = specification.get("components", {}).get("securitySchemes", {})
            contract = {
                "method": method,
                "path": route.path_format,
                "parameters": path.get("parameters", []),
                "operation": operation,
                "security": {key: schemes[key] for group in security for key in group},
                "handler": ast.dump(handler),
                "dependencies": function_dependencies(route.endpoint),
            }
            contract["components"] = linked_components(specification, contract)
            payload = json.dumps(contract, sort_keys=True, ensure_ascii=False).encode()
            operations[name] = hashlib.sha256(payload).hexdigest()
    return operations


def snapshot():
    from app.main import create_app
    from sample_api.main import app as sample_app
    from starlette.routing import Mount

    operations: dict[str, dict[str, str] | str] = {}
    portal: dict[str, dict[str, str]] = {}
    for mode in ("0", "1"):
        with patch.dict(os.environ, {"TSUGITE_DEMO": mode, "AWS_LAMBDA_FUNCTION_NAME": ""}):
            for name, digest in application_operations("portal", create_app()).items():
                portal.setdefault(name, {})[mode] = digest
    operations.update(portal)
    operations.update(application_operations("sample", sample_app))
    for mount in sample_app.routes:
        if isinstance(mount, Mount):
            scope = mount.path.strip("/") or "sample-root"
            operations.update(application_operations(scope, mount.app))
    return operations


def check_links(before, after, items, updated):
    expected = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
    covered = set()
    for path, body in items.items():
        section = body.partition("### 受入テスト\n")[2].partition("\n## ")[0]
        lines = section.splitlines()
        tests = {
            line.split("`")[1]
            for line in lines
            if line.startswith("- 受入テスト `") and line.count("`") >= 2
        }
        for line in lines:
            if not line.startswith(("- 公開操作", "- 廃止操作")):
                continue
            fields = line.split("`")
            if (
                len(fields) != 5
                or fields[0] not in {"- 公開操作 ", "- 廃止操作 "}
                or fields[2] != " → "
                or fields[4]
                or not fields[1]
                or not fields[3]
            ):
                raise ValueError(f"{path}: 公開操作と受入テストの指定が不正です　{line}")
            kind, name, test = fields[0].strip("- "), fields[1], fields[3]
            if test not in tests or (name in after) != (kind == "公開操作"):
                raise ValueError(f"{path}: 操作または受入テストに一致しません　{line}")
            if path in updated:
                covered.add(name)
    missing = expected - covered
    if missing:
        raise ValueError(
            "変更した要件に公開操作と受入テストを指定してください　" + "、".join(sorted(missing))
        )


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def compare(base_ref):
    base = git("merge-base", base_ref, "HEAD").strip()
    changes = git("diff", "--name-only", "--no-renames", "-z", base, "HEAD").split("\0")
    updated = {Path(path) for path in changes if path.startswith(f"{ITEMS}/")}
    with TemporaryDirectory() as directory:
        baseline = Path(directory) / "base"
        subprocess.run(["git", "worktree", "add", "--quiet", "--detach", baseline, base], check=True)
        try:
            snapshots = []
            for root in (baseline, Path.cwd()):
                env = {
                    **os.environ,
                    "PYTHONPATH": os.pathsep.join(map(str, (root, root / "packages/sample_api/src"))),
                }
                for variable in ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "GH_TOKEN"):
                    env.pop(variable, None)
                command = [
                    "uv",
                    "run",
                    "--locked",
                    "--no-dev",
                    "--inexact",
                    "--package",
                    "tsugite-backend",
                    "python",
                    str(Path(__file__).resolve()),
                    "--snapshot",
                ]
                snapshots.append(json.loads(subprocess.check_output(command, cwd=root, env=env)))
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", baseline], check=True)
    before, after = snapshots
    check_links(before, after, {p: p.read_text(encoding="utf-8") for p in ITEMS.rglob("*.md")}, updated)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--snapshot", action="store_true")
    mode.add_argument("--base")
    args = parser.parse_args()
    if args.snapshot:
        print(json.dumps(snapshot()))
    else:
        try:
            compare(args.base)
        except ValueError as error:
            sys.exit(str(error))
