"""PR前後の参照を比較し、新たに孤立したPython関数を報告する。"""

import argparse
import ast
import io
import os
import subprocess
import tarfile
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)
REFLECTION = {"locals", "vars", "eval", "exec", "globals", "currentframe", "_getframe", "f_locals"}


@dataclass(frozen=True)
class Finding:
    line: int
    reason: str
    blocking: bool = False


def names(nodes):
    return {
        node.id
        for statement in nodes
        for node in ast.walk(statement)
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
    }


def unreachable(edges, roots):
    pending = list(roots & edges.keys())
    reached = set(pending)
    while pending:
        targets = (edges[pending.pop()] & edges.keys()) - reached
        pending.extend(targets)
        reached.update(targets)
    return edges.keys() - reached


def declarations(body, local):
    return {
        node.name: node
        for node in body
        if isinstance(node, FUNCTION) and (local or node.name.startswith("_"))
    }


def registered(body, node):
    return (
        bool(node.decorator_list)
        or node.name.startswith("__")
        or sum(getattr(item, "name", None) == node.name for item in body) > 1
    )


def local_findings(node, prefix=""):
    for child in ast.iter_child_nodes(node):
        qualified = prefix
        if isinstance(child, (*FUNCTION, ast.ClassDef)):
            qualified += child.name + "."
        if isinstance(child, FUNCTION) and (defs := declarations(child.body, True)):
            roots = names(item for item in child.body if item not in defs.values())
            dynamic = any(
                isinstance(part, (ast.Global, ast.Nonlocal))
                or getattr(part, "id", None) in REFLECTION
                or getattr(part, "attr", None) in REFLECTION
                for part in ast.walk(child)
            )
            edges = {}
            effects = set()
            for name, fn in defs.items():
                edges[name] = names(fn.body)
                signature = [fn.args, *fn.decorator_list, *filter(None, [fn.returns])]
                roots.update(names(signature))
                if registered(child.body, fn):
                    roots.add(name)
                if fn.args.defaults or any(fn.args.kw_defaults) or fn.returns or fn.type_params:
                    effects.add(name)
                if any(arg.annotation for arg in ast.walk(fn.args) if isinstance(arg, ast.arg)):
                    effects.add(name)
            for name in unreachable(edges, roots):
                if dynamic or name in effects:
                    yield (
                        qualified + name,
                        Finding(defs[name].lineno, "名前空間参照や宣言時の評価を確認"),
                    )
                else:
                    yield (
                        qualified + name,
                        Finding(defs[name].lineno, "外側の処理から到達できない", True),
                    )
        yield from local_findings(child, qualified)


def imports(module, path):
    bindings = defaultdict(set)
    package = path.removesuffix(".py").replace("/", ".").split(".")[:-1]
    for node in ast.walk(module):
        if isinstance(node, ast.ImportFrom):
            parts = package[: len(package) - node.level + 1] if node.level else []
            source = ".".join(filter(None, [*parts, node.module]))
            for alias in node.names:
                bindings[alias.asname or alias.name].add(".".join(filter(None, [source, alias.name])))
        elif isinstance(node, ast.Import):
            for alias in node.names:
                first = alias.name.split(".")[0]
                bindings[alias.asname or first].add(alias.name if alias.asname else first)
    return bindings


def references(nodes, path, bindings, by_name):
    for statement in nodes:
        for node in ast.walk(statement):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if node.value in by_name:
                    yield path, node.value
                continue
            if not isinstance(node, (ast.Name, ast.Attribute)) or not isinstance(node.ctx, ast.Load):
                continue
            parts = []
            root = node
            while isinstance(root, ast.Attribute):
                parts.append(root.attr)
                root = root.value
            if not isinstance(root, ast.Name):
                continue
            if not parts:
                yield path, root.id
            for imported in bindings.get(root.id, ()):
                dotted = ".".join([imported, *reversed(parts)])
                owner, _, name = dotted.rpartition(".")
                for key in by_name.get(name, ()):
                    module = key[0].removesuffix(".py").replace("/", ".").removesuffix(".__init__")
                    if owner and (module == owner or module.endswith("." + owner)):
                        yield key


def inspect_sources(sources):
    modules = {path: ast.parse(source, filename=path) for path, source in sources.items()}
    by_name = defaultdict(set)
    candidates = {}
    for path, module in modules.items():
        if path.startswith("packages/") and "/tests/" not in path:
            for name, fn in declarations(module.body, False).items():
                candidates[path, name] = fn
                by_name[name].add((path, name))
    edges = {}
    roots = set()
    tests = set()
    result = {}
    for path, module in modules.items():
        bindings = imports(module, path)
        test = path.startswith("tests/") or "/tests/" in path
        for item in module.body:
            key = (path, getattr(item, "name", None))
            if candidates.get(key) is item:
                edges[key] = set(references(item.body, path, bindings, by_name))
                signature = [item.args, *item.decorator_list, *filter(None, [item.returns])]
                roots.update(references(signature, path, bindings, by_name))
                if registered(module.body, item):
                    roots.add(key)
            else:
                (tests if test else roots).update(references([item], path, bindings, by_name))
        if path.startswith("packages/") and not test:
            for name, finding in local_findings(module):
                result[path, name] = finding
    for key in unreachable(edges, roots):
        reason = "動的な参照や契約を確認"
        if key in tests:
            reason = "テスト側に参照があるが、実装側の入口は未確認"
        result[key] = Finding(candidates[key].lineno, reason)
    return result


def snapshot(revision):
    data = subprocess.check_output(["git", "archive", "--format=tar", revision, "--", "*.py"])
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        sources = {}
        for member in archive:
            if member.isfile():
                stream = archive.extractfile(member)
                assert stream is not None
                sources[member.name] = stream.read()
        return inspect_sources(sources)


def check(base, head):
    ancestor = subprocess.check_output(["git", "merge-base", base, head], text=True).strip()
    before = snapshot(ancestor)
    findings = []
    for key, finding in snapshot(head).items():
        old = before.get(key)
        if old is None or (old.reason, old.blocking) != (finding.reason, finding.blocking):
            path, name = key
            level = "CI違反" if finding.blocking else "要レビュー"
            message = f"{level} {path}:{finding.line} {name} — {finding.reason}"
            findings.append((finding.blocking, message))
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args()
    findings = check(args.base, args.head)
    report = "\n".join("    " + line for _, line in findings) or "新規の指摘はありません。"
    print(report)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a", encoding="utf-8") as stream:
            stream.write("### Pythonコードの必要性\n\n" + report + "\n")
    return int(any(blocking for blocking, _ in findings))


if __name__ == "__main__":
    raise SystemExit(main())
