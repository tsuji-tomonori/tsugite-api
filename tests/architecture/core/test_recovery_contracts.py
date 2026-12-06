"""障害時の各形式仕様と実装観測の対応、および必須CIの失敗判定を検査する。"""

import ast
from xml.etree import ElementTree

import pytest
import yaml

from tests.recovery.contracts import CASES, HERE
from tests.recovery.scenarios import recovery_cases
from tests.recovery.verify import FORMAL, INVALID, verify_report

from .project import ROOT


def test_recovery_contracts():
    """各障害の操作列に実装テストがあり、全件の成功と不変条件の反例を必須CIで照合する。"""
    expected = {"reviewrace", "jobdeadline", "specwrite", "boarddelivery", "releasepair", "inquiryrace"}
    assert set(INVALID) == expected == {key.split(".")[0] for key in CASES}
    assert {path.stem for path in (FORMAL / "recovery").glob("*.qnt")} == expected
    assert set(CASES) == recovery_cases().keys()
    for nodes in CASES.values():
        assert nodes
        for path, name in (node.split("::") for node in nodes):
            tree = ast.parse((ROOT / path).read_text())
            function = next(
                n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name.split("[")[0]
            )
            assert any(isinstance(n, ast.Assert) for n in ast.walk(function)), name
            assert any(
                isinstance(n, ast.Call) and ast.unparse(n.func) == "states" for n in ast.walk(function)
            ), name
    jobs = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text())["jobs"]
    job = jobs["table-contracts"]
    assert "if" not in job
    step = next(step for step in job["steps"] if "tests/recovery/check.sh" in step.get("run", ""))
    assert "if" not in step and not step.get("continue-on-error")
    assert step["env"]["RECOVERY_BASE_SHA"] == "${{ github.event.pull_request.base.sha }}"
    assert "table-contracts" in jobs["test"]["needs"]
    assert any('test "$TABLE_RESULT" = success' in s.get("run", "") for s in jobs["test"]["steps"])
    script = (HERE / "check.sh").read_text()
    for command in (
        "set -euo pipefail",
        "tests.recovery.verify\n",
        "pytest -q tests/recovery",
        "tests.recovery.verify --report",
        "bash tests/recovery/rollback.sh",
    ):
        assert command in script


def test_recovery_report_rejects_incomplete_results(tmp_path):
    """失敗・エラー・スキップ・未実行・重複したケースはいずれも成功として扱わない。"""
    path = tmp_path / "report.xml"
    suite = ElementTree.Element("testsuite")
    for nodes in CASES.values():
        for node in nodes:
            case = ElementTree.SubElement(suite, "testcase")
            props = ElementTree.SubElement(case, "properties")
            ElementTree.SubElement(props, "property", name="nodeid", value=node)
    tree = ElementTree.ElementTree(suite)
    tree.write(path)
    verify_report(path)
    first = suite[0]
    for tag in ("failure", "error", "skipped"):
        child = ElementTree.SubElement(first, tag)
        tree.write(path)
        with pytest.raises(AssertionError):
            verify_report(path)
        first.remove(child)
    for count in (0, 2):
        suite.remove(first)
        suite.extend([first] * count)
        tree.write(path)
        with pytest.raises(AssertionError):
            verify_report(path)
        if count == 0:
            suite.append(first)
