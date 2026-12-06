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
    return git("cat-file", "blob", blob)


@cache
def test_bodies(blob):
    result = {}
    tree = ast.parse(contents(blob))
    helpers = {
        node.name: node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not node.name.startswith("test_")
    }

    def dependencies(node):
        """同じモジュールの共通関数とfixtureを再帰的に追跡する。"""
        pending = [node]
        reached: dict[str, str] = {}
        while pending:
            current = pending.pop()
            names = {part.id for part in ast.walk(current) if isinstance(part, ast.Name)} | {
                part.arg for part in ast.walk(current) if isinstance(part, ast.arg)
            }
            for name in sorted(names & helpers.keys() - reached.keys()):
                helper = helpers[name]
                if ast.get_docstring(helper, clean=False) is not None:
                    helper.body.pop(0)
                reached[name] = ast.dump(helper)
                pending.append(helper)
        return sorted(reached.items())

    def collect(statements, prefix):
        for node in statements:
            if isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
                collect(node.body, prefix + node.name + "::")
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
                "test_"
            ):
                if ast.get_docstring(node, clean=False) is not None:
                    node.body.pop(0)
                result[prefix + node.name] = repr((ast.dump(node), dependencies(node)))

    collect(tree.body, "")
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
        if path.startswith(f"{ITEMS}/") and path.endswith(".md"):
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
    tests = {
        f"{path}::{name}": body
        for path in sorted(paths & tree.keys())
        for name, body in test_bodies(tree[path]).items()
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
