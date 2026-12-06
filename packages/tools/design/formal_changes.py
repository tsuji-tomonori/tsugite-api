"""変更した方針を、参照するQuintケースの定義と生成した操作・期待状態の差分に照合する。"""

import argparse
import ast
import json
import re
import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from fnmatch import fnmatchcase
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory

from packages.tools.design.policies import policies
from packages.tools.design.requirements import DEFINITION, read_vocabulary

ITEMS = "docs/requirements/items"
FORMAL = Path("tests/formal")
QUINT = FORMAL / "node_modules/.bin/quint"


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], encoding="utf-8")


@dataclass(frozen=True)
class Clause:
    text: str
    refs: frozenset[str]
    implementation_only: bool
    key: str = ""


def clauses(body: str) -> set[Clause]:
    policy = body.partition("## 決めた方針\n")[2].partition("### 受入テスト")[0]
    if not policy:
        return set()
    developer = body.startswith("# **開発者**は、")
    result = set()
    for condition in policies(body):
        refs = set()
        exception = False
        for line in condition.evidence:
            method, _, reason = line.partition(" — ")
            if method.startswith("> Quint "):
                refs.update(method.removeprefix("> Quint ").split())
            elif method.startswith("> 実装検証 test_"):
                category, _, detail = reason.partition("：")
                exception |= bool(detail.strip()) and (
                    category == "表示のみ"
                    or (developer and category == "開発工程")
                    or (body.startswith("# 品質目標　") and category in {"配備テンプレート", "信頼境界"})
                )
        result.add(Clause(" ".join(condition.text.split()), frozenset(refs), exception, condition.key))
    return result


def changed_items(base: str) -> Iterator[tuple[str, str, str]]:
    fields = iter(
        git("diff", "-M25%", "--name-status", "-z", base, "HEAD", "--", ITEMS).split("\0")[:-1]
    )
    for status in fields:
        old = new = next(fields)
        if status.startswith("R"):
            new = next(fields)
        before = "" if status == "A" else git("show", f"{base}:{old}")
        after = "" if status == "D" else git("show", f"HEAD:{new}")
        yield new, before, after


def model_declarations(source: str, domain: str) -> dict:
    """構文木の識別番号、コメントと宣言順に依存せず、式・型・文字列の内容を比較する。"""
    with TemporaryDirectory() as directory:
        model = Path(directory) / f"{domain}.qnt"
        output = Path(directory) / "ir.json"
        model.write_text(source, encoding="utf-8")
        subprocess.run([QUINT, "parse", model, "--out", output], check=True)
        ir = json.loads(
            output.read_text(encoding="utf-8"),
            object_hook=lambda obj: {k: v for k, v in obj.items() if k not in {"id", "doc"}},
        )
    module = next(m for m in ir["modules"] if m["name"] == domain)
    return {decl["name"]: decl for decl in module["declarations"]}


def referenced_names(node) -> Iterator[str]:
    """Quint式の名前参照と演算子の呼び出しをたどる。"""
    if isinstance(node, dict):
        if node.get("kind") == "name":
            yield node["name"]
        elif node.get("kind") == "app":
            yield node["opcode"]
        for value in node.values():
            yield from referenced_names(value)
    elif isinstance(node, list):
        for value in node:
            yield from referenced_names(value)


def relevant_declarations(declarations: dict, case: str) -> dict:
    pending = [case]
    reached = {}
    while pending:
        name = pending.pop()
        if name in declarations and name not in reached:
            reached[name] = declarations[name]
            pending.extend(referenced_names(reached[name]))
    return reached


def python_histories(source: str) -> dict:
    """Python正本から副作用なしに名前付き操作列を読み取る。"""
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


def model_changes(base: str) -> Callable[[str], bool]:
    changed = set(git("diff", "--name-only", "-z", base, "HEAD", "--", str(FORMAL)).split("\0"))

    @cache
    def declarations(revision: str, domain: str) -> dict:
        path = (FORMAL / f"{domain}.qnt").as_posix()
        if not git("ls-tree", "--name-only", revision, "--", path):
            return {}
        return model_declarations(git("show", f"{revision}:{path}"), domain)

    @cache
    def histories(revision: str) -> dict:
        for name in ("cases.py", "cases.json"):
            path = (FORMAL / name).as_posix()
            if git("ls-tree", "--name-only", revision, "--", path):
                source = git("show", f"{revision}:{path}")
                return python_histories(source) if name.endswith(".py") else json.loads(source)
        return {}

    @cache
    def changed_case(ref: str) -> bool:
        if not re.fullmatch(r"[A-Za-z_]\w*\.[A-Za-z_]\w*Test", ref):
            raise ValueError(f"Quintケースの指定が不正です: {ref}")
        domain, case = ref.split(".")
        if (FORMAL / f"{domain}.qnt").as_posix() not in changed:
            return False

        if histories(base).get(ref) == histories("HEAD").get(ref):
            return False
        return relevant_declarations(declarations(base, domain), case) != relevant_declarations(
            declarations("HEAD", domain), case
        )

    return changed_case


def history(body: str) -> set[str]:
    return {
        line
        for line in body.partition("### 変更履歴\n")[2].splitlines()
        if re.fullmatch(r"- \d{4}-\d{2}-\d{2} \S.*", line)
    }


def editorial(clause: Clause, before: set[Clause], records: set[str]) -> bool:
    return (
        bool(clause.key)
        and any(
            old.key == clause.key
            and old.refs == clause.refs
            and old.implementation_only == clause.implementation_only
            for old in before
        )
        and any(re.fullmatch(rf"- \S+ {clause.key} 規則変更なし：\S.*", line) for line in records)
    )


def check_model_history(base: str, items: list[tuple[str, str, str]]) -> list[str]:
    changed = git("diff", "--name-only", "-z", base, "HEAD", "--", "tests/formal/*.qnt").split("\0")
    domains = {Path(path).stem for path in changed if path and Path(path).parent == FORMAL}
    nested = {
        Path(path).relative_to(FORMAL).as_posix()
        for path in changed
        if path and Path(path).parent != FORMAL
    }
    linked = set()
    if not domains and not nested:
        return []
    before_after = {name: (before, after) for name, before, after in items}
    errors = []
    for path in sorted(Path(ITEMS).rglob("*.md")):
        body = path.read_text(encoding="utf-8")
        before, after = before_after.get(path.as_posix(), (body, body))
        references = {
            ref.partition(".")[0] for clause in clauses(after) | clauses(before) for ref in clause.refs
        }
        affected = domains & references
        patterns = re.findall(r"^<!-- 形式モデル (\S+) -->$", before + "\n" + after, re.MULTILINE)
        matches = {name for name in nested if any(fnmatchcase(name, pattern) for pattern in patterns)}
        linked.update(matches)
        affected.update(matches)
        if affected and not history(after) - history(before):
            errors.append(
                f"{path}: {', '.join(sorted(affected))} のモデル変更を変更履歴に追記してください"
            )
    errors.extend(f"{name}: 形式モデルを参照する要件が必要です" for name in sorted(nested - linked))
    return errors


def check(base_ref: str) -> None:
    base = git("merge-base", base_ref, "HEAD").strip()
    changed_case = model_changes(base)
    errors = []
    items = list(changed_items(base))
    glossary = Path(ITEMS).parent / "terms.json"
    terms = (
        {key: term["meaning"] for key, term in read_vocabulary(glossary).items()}
        if glossary.is_file()
        else {}
    )
    for path, before, after in items:
        old_id = re.search(r"^<!-- (REQ-\d+) -->$", before, re.MULTILINE)
        if old_id and after and old_id[0] not in after.splitlines():
            errors.append(f"{path}: 既存の要件ID {old_id[1]} を維持してください")
        if not old_id and terms:
            before = DEFINITION.sub(lambda m: f"**{m[1]}**" if terms.get(m[1]) == m[2] else m[0], before)
        old, new = clauses(before), clauses(after)
        # 移行前の原本に識別子を付けただけの条件は、従来の本文と参照で照合する。
        old = {
            next(
                (
                    c
                    for c in new
                    if not prev.key
                    and c.text == prev.text
                    and c.refs == prev.refs
                    and c.implementation_only == prev.implementation_only
                ),
                prev,
            )
            for prev in old
        }
        added = {c for c in new - old if not editorial(c, old, history(after) - history(before))}
        exempt = {c.key for c in (new - old) - added}
        # 同じ方針の参照を更新した場合は新しいケースで検査する。
        removed = {
            clause
            for clause in old - new
            if clause.refs
            and clause.key not in exempt
            and not any(
                c.refs
                and (
                    clause.key == c.key
                    if clause.key and c.key
                    else (clause.text == c.text or clause.refs & c.refs)
                )
                for c in added
            )
        }
        for clause in added:
            if not clause.refs and not clause.implementation_only:
                errors.append(f"{path}: {clause.text} — Quintケースか、実装検証の区分と理由が必要です")
        for clause in added | removed:
            if clause.refs and not any(changed_case(ref) for ref in sorted(clause.refs)):
                refs = " ".join(sorted(clause.refs))
                errors.append(
                    f"{path}: {clause.text} — 対応するQuintケースの定義と生成履歴を更新してください: {refs}"
                )
    errors.extend(check_model_history(base, items))
    if errors:
        raise ValueError("\n".join(sorted(set(errors))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    try:
        check(parser.parse_args().base)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
