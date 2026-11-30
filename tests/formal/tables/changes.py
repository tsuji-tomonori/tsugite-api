"""分岐点と先端のテーブル定義・移行処理を比較し、対応するQuintの変更を確認する。"""

import argparse
import ast
import copy
import json
import re
import subprocess
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path
from tempfile import TemporaryDirectory

from packages.tools.design.formal_changes import QUINT, git, referenced_names

DB = "packages/database/"
SRC = DB + "src/"
MODELS = SRC + "tsugite_db/models/"
REVISIONS = DB + "migrations/versions/"
FORMAL = "tests/formal/"
SPECS = FORMAL + "tables/"


def sources(ref, root, suffix):
    paths = git("ls-tree", "-rz", "--name-only", ref, "--", root).split("\0")
    return {path: git("show", f"{ref}:{path}") for path in paths if path.endswith(suffix)}


def python_tree(source):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node):
            del node.body[0]
    return tree


def table_names(tree):
    return {
        node.value.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "__tablename__" for target in node.targets)
        and isinstance(node.value, ast.Constant)
    }


def dependencies(path, tree):
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(SRC + alias.name.replace(".", "/") for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            root = Path(path).parents[node.level - 1] if node.level else Path(SRC)
            base = root / (node.module or "").replace(".", "/")
            modules.add(str(base))
            modules.update(str(base / alias.name) for alias in node.names)
    return {p + ext for p in modules for ext in (".py", "/__init__.py")}


def statements(tree):
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in {"upgrade", "downgrade"}:
            for statement in node.body:
                if isinstance(statement, ast.For) and isinstance(statement.iter, (ast.Tuple, ast.List)):
                    for element in statement.iter.elts:
                        branch = copy.copy(statement)
                        branch.iter = ast.Tuple(elts=[element], ctx=ast.Load())
                        yield node.name, branch
                else:
                    yield node.name, statement
        else:
            yield "", node


def referenced_tables(node, names):
    words = {
        word
        for child in ast.walk(node)
        if isinstance(child, ast.Constant) and isinstance(child.value, str)
        for word in re.findall(r"[A-Za-z_]\w*", child.value)
    }
    return words & names


def changed_tables(old, new):
    before, after = ({p: python_tree(s) for p, s in files.items()} for files in (old, new))
    names = {"alembic_version"}
    for tree in (*before.values(), *after.values()):
        names.update(table_names(tree))
    empty = python_tree("")
    changed = {
        p
        for p in before.keys() | after.keys()
        if ast.dump(before.get(p, empty)) != ast.dump(after.get(p, empty))
    }
    dependents = defaultdict(set)
    for files in (before, after):
        for path, tree in files.items():
            for dependency in dependencies(path, tree):
                if dependency not in files or table_names(files[dependency]):
                    continue
                dependents[dependency].add(path)
    pending = list(changed)
    affected = set()
    while pending:
        for path in dependents[pending.pop()]:
            if path not in affected:
                affected.add(path)
                pending.append(path)
    result = set()
    for path in changed | affected:
        trees = before.get(path, empty), after.get(path, empty)
        if path.startswith(MODELS):
            for tree in trees:
                result.update(table_names(tree))
        elif path.startswith(REVISIONS):
            old_stmts, new_stmts = (list(statements(t)) for t in trees)
            affected_nodes = []
            if path in affected:
                affected_nodes.extend(trees)
            else:
                seqs = [[(fn, ast.dump(s)) for fn, s in side] for side in (old_stmts, new_stmts)]
                for tag, a, b, c, d in SequenceMatcher(None, *seqs, autojunk=False).get_opcodes():
                    if tag != "equal":
                        affected_nodes.extend(stmt for _, stmt in old_stmts[a:b] + new_stmts[c:d])
            local = set.union(*(referenced_tables(t, names) for t in trees))
            for node in affected_nodes:
                result.update(referenced_tables(node, names) or local or names)
        elif path == DB + "migrations/env.py":
            if path in changed:
                result.update(names)
    return result


def declarations(root, table):
    path = root / SPECS / f"{table}.qnt"
    if not path.exists():
        return {}
    output = root / "ir.json"
    subprocess.run([QUINT, "parse", path, "--out", output], check=True)
    ir = json.loads(
        output.read_text(), object_hook=lambda d: {k: v for k, v in d.items() if k not in {"id", "doc"}}
    )
    modules = {
        module["name"]: {d.get("name", d.get("qualifiedName")): d for d in module["declarations"]}
        for module in ir["modules"]
    }
    reached = {}
    roots = (
        "columns",
        "primaryKey",
        "secondaryIndexes",
        "uniqueKeys",
        "crud",
        "createdAt",
        "additions",
        "backfilled",
        "init",
        "step",
        "safe",
    )
    pending = [(table, name) for name in roots]
    while pending:
        module, name = pending.pop()
        local, sep, member = name.partition("::")
        declaration = modules[module].get(local)
        if not declaration:
            continue
        if sep:
            pending.append((declaration["protoName"], member))
        if (module, local) in reached:
            continue
        reached[module, local] = declaration
        pending.extend((module, ref) for ref in referenced_names(declaration))
    return reached


def check_tables(tables, before, after):
    with TemporaryDirectory() as directory:
        roots = [Path(directory) / rev for rev in ("base", "head")]
        for root, files in zip(roots, (before, after), strict=True):
            for name, source in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source)
        missing = []
        for table in sorted(tables):
            if declarations(roots[0], table) == declarations(roots[1], table):
                missing.append(table)
    if missing:
        raise ValueError("対応するテーブルのQuint仕様を更新してください: " + ", ".join(missing))


def check(base_ref):
    base = git("merge-base", base_ref, "HEAD").strip()
    watched = [SRC, DB + "migrations/"]
    if not git("diff", "--name-only", base, "HEAD", "--", *watched):
        return
    trees = [sources(ref, DB, ".py") for ref in (base, "HEAD")]
    tables = changed_tables(*trees)
    if tables:
        check_tables(tables, *(sources(ref, FORMAL, ".qnt") for ref in (base, "HEAD")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    try:
        check(parser.parse_args().base)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
