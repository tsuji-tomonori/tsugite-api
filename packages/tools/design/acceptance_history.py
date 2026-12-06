"""Gitの二つの版で受入テストと要件履歴を逆引きし、未登録と更新漏れを検出する。"""

import argparse
import ast
import json
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import PurePosixPath

from packages.tools.design.formal_changes import history
from packages.tools.design.requirements import ITEMS, requirement_id

E2E = "tests/e2e/"
DEPLOYED = E2E + "deployed/"


def git(*args):
    return subprocess.check_output(["git", *args]).decode("utf-8")


@cache
def contents(blob):
    return git("cat-file", "blob", blob).replace("\r\n", "\n")


FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


@cache
def test_module(blob):
    tree = ast.parse(contents(blob))
    functions = {node.name: node for node in tree.body if isinstance(node, FUNCTIONS)}
    imports = [node for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom))]
    for node in ast.walk(tree):
        if isinstance(node, FUNCTIONS) and ast.get_docstring(node, clean=False) is not None:
            node.body.pop(0)
    return tree, functions, imports


def helper_resolver(tree):
    @cache
    def module_path(current, module, level=0):
        parent = PurePosixPath(current).parent
        qualified = module.replace(".", "/")
        if level:
            roots = [parent.parents[level - 2] if level > 1 else parent]
        else:
            roots = [PurePosixPath("."), parent]
        for root in roots:
            prefix = (root / qualified).as_posix()
            for path in (prefix + ".py", prefix + "/__init__.py"):
                if path in tree and ("tests" in PurePosixPath(path).parts or path == "conftest.py"):
                    return path
        return None

    @cache
    def imports(path):
        aliases = {}
        for node in test_module(tree[path])[2]:
            for alias in node.names:
                if isinstance(node, ast.ImportFrom):
                    base = node.module or ""
                    target = module_path(path, base, node.level)
                    nested = module_path(path, ".".join(filter(None, (base, alias.name))), node.level)
                    if nested or target:
                        aliases[alias.asname or alias.name] = (
                            nested or target,
                            None if nested else alias.name,
                        )
                elif target := module_path(path, alias.name):
                    aliases[alias.asname or alias.name] = (target, None)
        return aliases

    @cache
    def fixtures(path):
        found: dict[str, tuple[tuple[str, str], bool]] = {}
        for directory in PurePosixPath(path).parents:
            source = (directory / "conftest.py").as_posix()
            if source not in tree:
                continue
            for name, function in test_module(tree[source])[1].items():
                for decorator in function.decorator_list:
                    target = decorator.func if isinstance(decorator, ast.Call) else decorator
                    if ast.unparse(target).split(".")[-1] != "fixture":
                        continue
                    options = {}
                    if isinstance(decorator, ast.Call):
                        options = {
                            arg.arg: arg.value.value
                            for arg in decorator.keywords
                            if isinstance(arg.value, ast.Constant)
                        }
                    fixture_name = options.get("name")
                    if not isinstance(fixture_name, str):
                        fixture_name = name
                    found.setdefault(fixture_name, ((source, name), options.get("autouse") is True))
        return found

    def dependencies(path, node):
        pending = [(path, node)]
        reached: dict[tuple[str, str], str] = {}
        while pending:
            source, function = pending.pop()
            _, local, _ = test_module(tree[source])
            aliases = imports(source)
            scoped = fixtures(path)
            targets = {key for key, automatic in scoped.values() if automatic and function is node}
            for part in ast.walk(function):
                if isinstance(part, ast.Name):
                    if part.id in local:
                        targets.add((source, part.id))
                    elif part.id in aliases and aliases[part.id][1]:
                        targets.add(aliases[part.id])
                elif isinstance(part, ast.Attribute):
                    alias = aliases.get(ast.unparse(part.value))
                    if alias and alias[1] is None:
                        targets.add((alias[0], part.attr))
            arguments = (*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs)
            for arg in arguments:
                name = arg.arg
                if name in local:
                    targets.add((source, name))
                elif name in aliases and aliases[name][1]:
                    targets.add(aliases[name])
                elif name in scoped and (function.name.startswith("test_") or function.decorator_list):
                    targets.add(scoped[name][0])
            for key in targets - reached.keys():
                other, name = key
                helper = test_module(tree[other])[1].get(name)
                if helper is not None:
                    reached[key] = ast.dump(helper)
                    pending.append((other, helper))
        return sorted(reached.items())

    return dependencies


def test_bodies(path, tree, resolve):
    result = {}
    module = test_module(tree[path])[0]

    def dependencies(node):
        return resolve(path, node)

    def collect(statements, prefix):
        for node in statements:
            if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                collect(node.body, prefix + node.name + "::")
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
                "test_"
            ):
                result[prefix + node.name] = repr((ast.dump(node), dependencies(node)))

    collect(module.body, "")
    return result


@cache
def source_value(path, blob):
    if path.endswith(".json"):
        return json.loads(contents(blob))
    if path.endswith(".py"):
        tree = ast.parse(contents(blob))
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if ast.get_docstring(node, clean=False) is not None:
                    node.body.pop(0)
        return ast.dump(tree)
    return blob


@dataclass
class Revision:
    owners: dict[str, set[str]]
    reasons: dict[str, set[str]]
    tests: dict[str, str]
    sources: dict[str, set[str]]
    tree: dict[str, str]


def read_revision(ref):
    tree = {}
    for entry in git("ls-tree", "-rz", ref).split("\0"):
        if entry:
            meta, path = entry.split("\t", 1)
            tree[path] = meta.split()[2]
    sources = defaultdict(set)
    owners = defaultdict(set)
    reasons = {}
    for path, blob in tree.items():
        if path.startswith(f"{ITEMS.as_posix()}/") and path.endswith(".md"):
            body = contents(blob)
            key = requirement_id(body) or path
            reasons[key] = history(body)
            section = body.partition("### 受入テスト\n")[2].split("\n##", 1)[0]
            for line in section.splitlines():
                label, separator, fields = line.partition(" `")
                if label not in {"- 実装原本", "- 配備後テスト", "- 受入テスト"}:
                    continue
                target, closing, _ = fields.partition("`")
                if not (separator and closing and target):
                    raise ValueError(f"{key}: 参照先を指定してください　{line}")
                if label == "- 実装原本":
                    sources[target].add(key)
                elif (label == "- 配備後テスト") != target.startswith(DEPLOYED):
                    raise ValueError(f"{key}: 実行環境に合うテスト区分を指定してください　{target}")
                else:
                    owners[target].add(key)
    paths = {node.partition("::")[0] for node in owners}
    paths.update(
        path
        for path in tree
        if path.startswith(E2E)
        and (PurePosixPath(path).match("test_*.py") or PurePosixPath(path).match("*_test.py"))
    )
    resolve = helper_resolver(tree)
    tests = {
        f"{path}::{name}": body
        for path in sorted(paths & tree.keys())
        for name, body in test_bodies(path, tree, resolve).items()
    }
    return Revision(owners, reasons, tests, sources, tree)


def findings(before, after):
    errors = []
    for path in sorted(before.sources.keys() | after.sources.keys()):
        if path in after.sources and path not in after.tree:
            errors.append(f"実装原本が存在しません　{path}")
        old, new = before.tree.get(path), after.tree.get(path)
        previous = before.sources.get(path, set())
        current = after.sources.get(path, set())
        unchanged = old == new or (old and new and source_value(path, old) == source_value(path, new))
        affected = previous - current if unchanged else previous | current
        for key in sorted(affected):
            if key in after.reasons and not after.reasons[key] - before.reasons.get(key, set()):
                errors.append(f"{key}: 実装原本の変更を要件の変更履歴に記録してください　{path}")
    for node in sorted(after.tests):
        if node.startswith(E2E) and node not in after.owners:
            errors.append(f"要件に未登録のE2E　{node}")
    for node in sorted(before.owners.keys() | after.owners.keys()):
        if node not in after.tests and node in after.owners:
            errors.append(f"検証先が存在しません　{node}")
        if before.tests.get(node) == after.tests.get(node):
            previous = before.owners.get(node, set())
            current = after.owners.get(node, set())
            for key in sorted(previous ^ current):
                if key in after.reasons and not after.reasons[key] - before.reasons.get(key, set()):
                    errors.append(
                        f"{key}: 受入テストの参照変更を要件の変更履歴に記録してください　{node}"
                    )
            continue
        for key in sorted(before.owners.get(node, set()) | after.owners.get(node, set())):
            if key in after.reasons and not after.reasons[key] - before.reasons.get(key, set()):
                errors.append(f"{key}: 受入テストの変更を要件の変更履歴に記録してください　{node}")
    return errors


def compare(base, head):
    ancestor = git("merge-base", base, head).strip()
    return findings(read_revision(ancestor), read_revision(head))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args()
    issues = compare(args.base, args.head)
    if issues:
        sys.exit("\n".join(issues))
    print("E2Eの全件と、変更した受入テストに対応する要件履歴を確認しました")
