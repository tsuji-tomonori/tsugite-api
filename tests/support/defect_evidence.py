"""隔離した正常版と単一欠陥版で、発行SQLと指定された検査式の差を記録する。"""

import argparse
import ast
import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree

from packages.tools.design.refinement_evidence import MUTATION_OBLIGATIONS
from packages.tools.testing.mutation_test import MUTATIONS, copy_sources, detected, run_test

# 業務上必要な差分の形だけを指定し、変異・実装ファイル・検出先は既存のカタログから取得する。
SQL_CHANGES = {
    "一覧で別人の申請を混入": ("access_rights.subject IS NULL AND ", ""),
    "商品と申請の結合条件を削除": (
        "JOIN assets ON assets.id = access_rights.asset_id",
        "JOIN assets ON assets.id = assets.id",
    ),
    "月次集計から環境を除去": (" AND invocation_logs.environment = ?", ""),
    "利用申請と競合した商品更新の版条件を除去": (
        " AND assets.revision = ? RETURNING id",
        " RETURNING id",
    ),
    "呼び出し名の一意制約を外す": (", UNIQUE (slug)", ""),
    "既存の認証情報の発行時刻を移行時に補填しない": (
        "UPDATE api_keys SET created = ? WHERE created IS NULL",
        "UPDATE api_keys SET created = ? WHERE created IS NOT NULL",
    ),
}
CONTROL = "月次集計から環境を除去"


def mandatory():
    names = {item.mutation for item in MUTATION_OBLIGATIONS} | SQL_CHANGES.keys()
    matches = [m for m in MUTATIONS if m.name in names]
    if Counter(m.name for m in matches) != Counter(names) or not all(m.observation for m in matches):
        raise ValueError("必須変異の欠落・重複・検査式の未指定があります")
    return {m.name: m for m in matches}


def assertion(mutation):
    path = Path(mutation.test.partition("::")[0])
    text = path.read_text()
    nodes = [
        n
        for n in ast.walk(ast.parse(text))
        if isinstance(n, ast.Assert) and n.msg and f"[{mutation.observation}]" in ast.unparse(n.msg)
    ]
    if len(nodes) != 1:
        raise ValueError(f"{mutation.test}: 検査式 [{mutation.observation}] が一意に定まりません")
    node = nodes[0]
    return {
        "file": str(path),
        "line": node.lineno,
        "expression": ast.unparse(node.test),
        "statement": ast.get_source_segment(text, node),
    }


def classify(result, cases, mutation):
    if (
        "SyntaxError:" in result.stdout + result.stderr
        or "IndentationError:" in result.stdout + result.stderr
    ):
        return "syntax"
    if any(c.find("skipped") is not None for c in cases):
        return "skipped"
    if not cases or any(c.find("error") is not None for c in cases) or result.returncode not in (0, 1):
        return "setup"
    if len(cases) != 1 or [
        p.get("value") for p in cases[0].findall("properties/property[@name='nodeid']")
    ] != [mutation.test]:
        return "unknown"
    if detected(result.returncode, cases, mutation.test, mutation.observation):
        return "detected"
    failure = cases[0].find("failure")
    if result.returncode == 0 and failure is None:
        return "passed"
    if failure is not None and failure.get("message", "").startswith("AssertionError"):
        return "other-assertion"
    return "unexpected-error"


def attempt(workspace, mutation):
    try:
        result, cases = run_test(workspace, mutation.test)
        status = classify(result, cases, mutation)
        logs = [
            json.loads(p.attrib["value"])
            for c in cases
            for p in c.findall("properties/property[@name='statements']")
        ]
    except subprocess.TimeoutExpired:
        return "timeout", {}
    except ElementTree.ParseError, ValueError, KeyError:
        return "unknown", {}
    return status, logs[0] if len(logs) == 1 else {}


def inject(workspace, mutation, omit=None):
    path = workspace / mutation.source
    source = path.read_text()
    if source.count(mutation.before) != 1 or mutation.before == mutation.after:
        return "unknown", {}
    if omit:
        test = workspace / omit["file"]
        original = test.read_text()
        if original.count(omit["statement"]) != 1:
            return "unknown", {}
        test.write_text(original.replace(omit["statement"], "pass"))
    try:
        path.write_text(source.replace(mutation.before, mutation.after))
        return attempt(workspace, mutation)
    finally:
        path.write_text(source)
        if omit:
            test.write_text(original)


def inspect_change(name, normal, mutated):
    if not normal or not mutated:
        return []
    if name in SQL_CHANGES:
        old, new = SQL_CHANGES[name]
        return [
            [sql, sql.replace(old, new)]
            for sql in sorted(normal)
            if old in sql and sql not in mutated and sql.replace(old, new) in mutated
        ]
    if name == "公開審査だけを公開版の保存前に部分確定する":
        return [
            [old, new]
            for old in sorted(normal)
            for new in sorted(mutated)
            if old.startswith("ROLLBACK UPDATE assets SET")
            and "INSERT INTO spec_releases" in old
            and new.startswith("COMMIT UPDATE assets SET")
            and "INSERT INTO spec_releases" not in new
            and mutated[new] > normal.get(new, 0)
        ]
    # 認可と回答済み判定はPythonの分岐を変更する。SQL文の書換えを主張しない。
    return []


def run_one(workspace, mutation):
    entry = {
        "test": mutation.test,
        "source": mutation.source,
        "observation": mutation.observation,
        "classification": "必須非等価",
        "baseline": "未実行",
        "outcome": "未実行",
    }
    try:
        entry["assertion"] = assertion(mutation)
    except ValueError:
        entry["outcome"] = "missing-assertion"
        return entry
    entry["baseline"], normal = attempt(workspace, mutation)
    if entry["baseline"] != "passed":
        return entry
    status, changed = inject(workspace, mutation)
    entry["outcome"] = "survived" if status == "passed" else status
    entry["normal"] = normal
    entry["mutated"] = changed
    entry["difference"] = inspect_change(mutation.name, normal, changed)
    if mutation.name == CONTROL:
        weakened, _ = inject(workspace, mutation, entry["assertion"])
        entry["without_assertion"] = "survived" if weakened == "passed" else weakened
    return entry


def verify(data, commit):
    selected = mandatory()
    if data["commit"] != commit or selected.keys() != data["results"].keys():
        raise ValueError("対象SHAまたは必須変異の集合が異なります")
    for name, mutation in selected.items():
        row = data["results"][name]
        if (
            row["baseline"] != "passed"
            or row["outcome"] != "detected"
            or row["classification"] != "必須非等価"
            or row["test"] != mutation.test
            or row["source"] != mutation.source
            or row["observation"] != mutation.observation
            or row["assertion"] != assertion(mutation)
        ):
            raise ValueError(
                f"{name} {mutation.test} [{mutation.observation}]: {row['baseline']} / {row['outcome']}"
            )
        delta = inspect_change(name, row["normal"], row["mutated"])
        if (
            not row["normal"]
            or not row["mutated"]
            or delta != row["difference"]
            or ((name in SQL_CHANGES or mutation.observation == "publication-rollback") and not delta)
        ):
            raise ValueError(f"{name}: 意図したSQL・取引の差がありません")
        if name == CONTROL and row.get("without_assertion") != "survived":
            raise ValueError(f"{name}: 検査式を削除しても欠陥が生存しません")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    head = ["git", "rev-parse", "HEAD"]
    commit = subprocess.check_output(head, text=True).strip()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    results = {}
    data = {
        "commit": commit,
        "results": results,
        "scope": "PR・定期とも必須全件、試験ごとに独立した合成SQLite",
    }
    with (
        TemporaryDirectory() as directory,
        patch.dict(os.environ, {"PYTEST_PLUGINS": "tests.support.defect_sql"}),
    ):
        workspace = Path(directory)
        copy_sources(workspace)
        for name, mutation in mandatory().items():
            row = run_one(workspace, mutation)
            results[name] = row
            args.output.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True) + "\n")
            print(
                f"{name} [{mutation.observation}] {row['baseline']} / {row['outcome']} SQL・取引差 {len(row.get('difference', []))}",
                flush=True,
            )
    verify(data, subprocess.check_output(head, text=True).strip())
    print(f"必須非等価 {len(results)}/{len(results)} 件を検出。検査式の除去で生存を確認しました")


if __name__ == "__main__":
    main()
