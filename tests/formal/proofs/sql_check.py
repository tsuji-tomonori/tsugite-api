"""発行SQL・スキーマ・変換器を同じコミットで固定し、定理と実測を別々に検証する。"""

import argparse
import json
import os
from pathlib import Path

from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.schema import CreateTable

from tests.formal.proofs import verify
from tests.formal.proofs.sql_input import TABLES, TARGETS, select
from tests.formal.proofs.sql_lean import module
from tests.formal.proofs.sql_regression import generate, regression, replay, witness
from tests.formal.proofs.sql_replay import DEFECTS, FIXTURES, business, seed


def context(execution, commit):
    """再集計時にも同じ入力から命題を組み直す。新しいSQLへの古い証明の流用を許さない。"""
    if execution["commit"] != commit or execution["passed"] is not True:
        raise ValueError("対象外のSHAまたは発行SQLの採取が未完了")
    inputs, excluded = select(execution)
    source, goals = module(inputs)
    ddl = {
        dialect.name: {t.name: str(CreateTable(t).compile(dialect=dialect)) for t in TABLES.values()}
        for dialect in (sqlite.dialect(), postgresql.dialect())
    }
    paths = [
        *verify.HERE.glob("sql_*.py"),
        verify.HERE / "SqlSpec.lean",
        verify.ROOT / "tests/support/operation_sql.py",
        *(verify.ROOT / f"packages/database/src/tsugite_db/models/{name}.py" for name in TABLES),
    ]
    return dict(
        commit=commit,
        inputs=inputs,
        ddl=ddl,
        excluded=excluded,
        samples=sorted(execution["samples"]),
        source=source,
        hashes={str(f.relative_to(verify.ROOT)): verify.digest(f.read_text()) for f in sorted(paths)},
        lean=verify.LEAN,
        checker=verify.CHECKER,
        batteries=verify.BATTERIES,
    ), goals


def measure(path):
    commit = verify.git("rev-parse", "HEAD").strip()
    identity, goals = context(json.loads(path.read_text()), commit)
    inputs = identity["inputs"]
    databases, examples = {}, {}
    for url in ("sqlite://", os.environ["TABLE_TEST_POSTGRES_URL"]):
        data = replay(inputs, url, examples)
        source = generate(examples)
        regression(path, source, url)
        databases[data["database"]] = {**data, "regressions": sorted(DEFECTS)}
    proofs = verify.check_module(identity["source"], goals, verify.toolchain())
    return dict(
        identity=identity,
        proofs=proofs,
        databases=databases,
        examples=examples,
        regression=source,
        seed=seed(),
        cases=FIXTURES,
    )


def validate_databases(data):
    if set(data["databases"]) != {"sqlite", "postgresql"} or set(data["examples"]) != set(DEFECTS):
        raise ValueError("実DBでの比較または反例の不足")
    if (
        data["regression"] != generate(data["examples"])
        or data["seed"] != seed()
        or json.dumps(data["cases"], sort_keys=True) != json.dumps(FIXTURES, sort_keys=True)
    ):
        raise ValueError("回帰試験と合成入力が一致しません")
    normal = {
        f"{name}-{i}": business(name, args, seed())
        for name, cases in FIXTURES.items()
        for i, args in enumerate(cases)
    }
    for db, report in data["databases"].items():
        results = report["results"]
        if (
            report["database"] != db
            or not report["version"]
            or report["regressions"] != sorted(DEFECTS)
            or results.keys() != normal.keys() | DEFECTS.keys()
        ):
            raise ValueError(f"{db} DB版・検査件数の不足")
        for key, expected in normal.items():
            if results[key] != dict(model=expected, observed=expected, expected=expected):
                raise ValueError(f"{db} {key} 業務仕様・変換器・DBの不一致")
        for defect, (name, i, *_) in DEFECTS.items():
            expected = business(name, FIXTURES[name][i], data["examples"][defect])
            if results[defect]["expected"] != expected or not witness(defect, results[defect]):
                raise ValueError(f"{db} {defect} 欠陥の検出理由が不一致")
    if data["databases"]["sqlite"]["results"] != data["databases"]["postgresql"]["results"]:
        raise ValueError("SQLiteとPostgreSQLの結果が異なります")


def link(data, execution, commit, reverse, claims):
    identity, goals = context(execution, commit)
    if identity != data["identity"] or data["proofs"].keys() != goals.keys():
        raise ValueError("SQL・DDL・変換器・証明の検証結果が古いか不足しています")
    validate_databases(data)
    for name, (goal, claim) in goals.items():
        row = data["proofs"][name]
        if (
            row["goal"] != goal
            or row["claim"] != claim
            or not claims[claim]["tests"]
            or row["declarations"] <= 0
            or not set(row["axioms"]) <= verify.AXIOMS
            or not {f"Tsugite.{goal}", f"Tsugite.{name}", *row["axioms"]} <= set(row["dependencies"])
        ):
            raise ValueError(f"{claim} SQLの命題・依存先・実装検査の不足")
    for name, target in TARGETS.items():
        row = identity["inputs"][name]
        refs = [*identity["hashes"], "SQL " + row["sql"], "SQL " + row["id"], "Lean sql" + name.title()]
        for ref in refs:
            reverse[ref] = sorted(set(reverse.get(ref, ())) | {target.claim})
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operations", type=Path)
    args = parser.parse_args()
    result = measure(args.operations)
    validate_databases(result)
    destination = args.operations.with_name("sql-refinement.json")
    destination.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
    print("SQLの命題", len(result["proofs"]), "件を再検査")
    for db in result["databases"].values():
        print(
            db["database"],
            db["version"],
            "三者照合",
            len(db["results"]) - len(DEFECTS),
            "件、欠陥",
            len(DEFECTS),
            "件",
        )
