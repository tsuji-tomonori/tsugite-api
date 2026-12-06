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


def scope_findings(body, local, external, test_refs):
    candidates = {
        node.name: node
        for node in body
        if isinstance(node, FUNCTION) and (local or node.name.startswith("_"))
    }
    if not candidates:
        return
    roots = names(node for node in body if node not in candidates.values()) | external
    dynamic = any(
        isinstance(part, (ast.Global, ast.Nonlocal))
        or getattr(part, "id", None) in REFLECTION
        or getattr(part, "attr", None) in REFLECTION
        for statement in body
        for part in ast.walk(statement)
    )
    edges = {}
    effects = set()
    for name, node in candidates.items():
        edges[name] = names(node.body) & candidates.keys()
        defaults = [*node.args.defaults, *filter(None, node.args.kw_defaults)]
        annotations = [arg.annotation for arg in ast.walk(node.args) if isinstance(arg, ast.arg)]
        annotations.append(node.returns)
        roots.update(names([*node.decorator_list, *defaults, *filter(None, annotations)]))
        if defaults or any(annotations) or getattr(node, "type_params", ()):
            effects.add(name)
        # 登録時に実行されるデコレータと特殊メソッドを入口として扱う。
        if node.decorator_list or name.startswith("__"):
            roots.add(name)
        if sum(getattr(item, "name", None) == name for item in body) > 1:
            roots.add(name)
    pending = list(roots & candidates.keys())
    reached = set(pending)
    while pending:
        targets = edges[pending.pop()] - reached
        pending.extend(targets)
        reached.update(targets)
    for name in sorted(candidates.keys() - reached):
        line = candidates[name].lineno
        if local and not dynamic and name not in effects:
            yield name, Finding(line, "外側の処理から到達する参照がないローカル関数", True)
        elif not local and name in test_refs:
            yield name, Finding(line, "テスト側に参照があるが、実装側の入口は未確認")
        else:
            yield name, Finding(line, "静的に入口を確認できないため、動的な参照や契約を確認")


def local_scopes(node, prefix=""):
    for child in ast.iter_child_nodes(node):
        qualified = prefix
        if isinstance(child, (*FUNCTION, ast.ClassDef)):
            qualified += child.name + "."
            if isinstance(child, FUNCTION):
                yield qualified, child.body
        yield from local_scopes(child, qualified)


def inspect_sources(sources):
    modules = {path: ast.parse(source, filename=path) for path, source in sources.items()}
    external = defaultdict(set)
    test_refs = set()
    for path, module in modules.items():
        for node in ast.walk(module):
            if isinstance(node, ast.ImportFrom):
                refs = [alias.name for alias in node.names]
            elif isinstance(node, ast.Attribute):
                refs = [node.attr]
            else:
                continue
            for ref in refs:
                if path.startswith("tests/") or "/tests/" in path:
                    test_refs.add(ref)
                else:
                    external[ref].add(path)
    result = {}
    for path, module in modules.items():
        if not path.startswith("packages/") or "/tests/" in path:
            continue
        # 他モジュールの同名参照は保守的に保護する。公開名と文字列による登録も保持する。
        roots = {name for name, paths in external.items() if paths - {path}}
        for node in ast.walk(module):
            if isinstance(node, ast.Attribute):
                roots.add(node.attr)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                roots.add(node.value)
        for name, finding in scope_findings(module.body, False, roots, test_refs):
            result[path, name] = finding
        for prefix, body in local_scopes(module):
            for name, finding in scope_findings(body, True, set(), set()):
                result[path, prefix + name] = finding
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
