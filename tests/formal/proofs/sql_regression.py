"""SQLと変換器の反例を同じ観測点で縮小し、正常版と欠陥版を実DBで再試験する。"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

from tests.formal.proofs.sql_replay import DEFECTS, FIXTURES, compare, isolated, seed
from tests.formal.proofs.verify import ROOT


def witness(defect, result):
    expected, observed, model = (result[k] for k in ("expected", "observed", "model"))
    if defect == "translation":
        return expected == observed and expected["count"] < model["count"]
    if expected != model:
        return False
    if defect == "duplicates":
        return expected["count"] > 0 and observed["rows"] == [
            r for r in expected["rows"] for _ in range(2)
        ]
    if defect.startswith("stale"):
        return expected["count"] == 0 and observed["count"] == 1 and len(observed["changed"]) == 1
    if defect == "null":
        return expected["count"] > 0 and observed["count"] < expected["count"]
    return observed["count"] > expected["count"]


def reduce_case(conn, inputs, defect):
    """一行ずつ不要な入力を消す。別DBでも同じ最初の相違を確認する。"""
    name, case, *_ = DEFECTS[defect]
    row = inputs[name]
    data = seed()
    for source, rows in data.items():
        for record in rows.copy():
            smaller = {**data, source: [r for r in data[source] if r != record]}
            if witness(defect, compare(conn, row, name, case, smaller, defect)):
                data[source] = smaller[source]
    return data


def replay(inputs, url, examples):
    results = {}
    with isolated(url) as (conn, version):
        for name, cases in FIXTURES.items():
            for i in range(len(cases)):
                result = compare(conn, inputs[name], name, i, seed())
                if result["observed"] != result["expected"] or result["expected"] != result["model"]:
                    raise ValueError(f"{inputs[name]['claim']} {name} 入力{i}の比較で不一致 {result}")
                results[f"{name}-{i}"] = result
        for defect, (name, i, *_) in DEFECTS.items():
            if defect not in examples:
                examples[defect] = reduce_case(conn, inputs, defect)
            result = compare(conn, inputs[name], name, i, examples[defect], defect)
            if not witness(defect, result):
                raise ValueError(f"{inputs[name]['claim']} {defect} 指定した欠陥を再現できません")
            results[defect] = result
        return dict(database=conn.dialect.name, version=version, results=results)


def generate(examples):
    """実行時に指定した観測を読み直す。採取時の値や実運用の接続先を埋め込まない。"""
    source = '''"""環境制限、共有利用権と更新対象を実行SQLで再確認する。"""

import json
import os
from pathlib import Path

from tests.formal.proofs.sql_input import select
from tests.formal.proofs.sql_replay import compare, isolated

inputs = select(json.loads(Path(os.environ["SQL_OPERATIONS"]).read_text()))[0]
'''
    for defect, (name, i, *_) in DEFECTS.items():
        source += f'''

def test_{defect}():
    """{name} の合成入力で業務上の許容行、変換結果、確定結果の一致を確認する。"""
    data = json.loads({json.dumps(examples[defect], sort_keys=True)!r})
    fault = "{defect}" if os.getenv("SQL_INJECT") == "1" else None
    with isolated(os.getenv("SQL_DATABASE", "sqlite://")) as (conn, _):
        result = compare(conn, inputs["{name}"], "{name}", {i}, data, fault)
    assert result["expected"] == result["model"] == result["observed"], "[sql-{defect}]"
'''
    return source


def targeted(cases, code, broken):
    if code != int(broken) or len(cases) != len(DEFECTS):
        return False
    if {t.get("name") for t in cases} != {"test_" + key for key in DEFECTS}:
        return False
    for test in cases:
        if any(test.find(k) is not None for k in ("skipped", "error")):
            return False
        failure = test.find("failure")
        if (failure is not None) != broken:
            return False
        marker = "[sql-" + test.get("name").removeprefix("test_") + "]"
        if broken and marker not in failure.get("message", ""):
            return False
    return True


def regression(path, source, url):
    with tempfile.TemporaryDirectory() as temp:
        file = Path(temp) / "test_generated_sql.py"
        report = file.with_suffix(".xml")
        file.write_text(source)
        for broken in (False, True):
            env = {
                **os.environ,
                "SQL_INJECT": str(int(broken)),
                "SQL_OPERATIONS": str(path.resolve()),
                "SQL_DATABASE": url,
                "PYTHONPATH": str(ROOT),
            }
            report.unlink(missing_ok=True)
            process = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=short", f"--junitxml={report}", str(file)],
                cwd=temp,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
            cases = list(ElementTree.parse(report).iter("testcase")) if report.exists() else []
            if not targeted(cases, process.returncode, broken):
                raise ValueError(
                    f"生成試験の失敗理由が不一致 変異あり={broken} 終了値={process.returncode}"
                )
