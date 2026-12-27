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
    expected = {
        "interleavings",
        "reviewrace",
        "jobdeadline",
        "specwrite",
        "boarddelivery",
        "releasepair",
        "inquiryrace",
    }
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


def test_interleaving_evidence(tmp_path):
    """確定時の版、認可と送信、通知・監査の観測が欠けた場合や、古いコミットの結果を拒否する。"""
    import json

    from tests.recovery.contracts import states
    from tests.recovery.interleaving_evidence import check_row, collect
    from tests.recovery.schedules import SCHEDULES, outcomes

    suite = ElementTree.Element("testsuite")
    for name, (kind, order) in SCHEDULES.items():
        key = f"interleavings.{name}Test"
        trace = states(key)
        final = trace[-1]
        row = {
            "case": name,
            "order": order,
            "codes": outcomes(trace),
            "notifications": 0,
            "committed": [{"table": "audit_events", "change": "insert"}],
            "afterRetry": [],
            "readVersion": 1,
        }
        if kind == "role":
            row["actions"] = {"admin.revoke" if name == "demote" else "member.delete": 1}
        elif kind == "review":
            row["actions"] = {"step.approve": 2, "approve": 1}
        elif kind == "move":
            row["actions"] = {"unit.transfer": 1, "revoke": 1}
        else:
            failures = order.count("x")
            success = name in {"sent", "retry"}
            row.update(
                simulated40001=failures,
                forwarded=int(success),
                checks=5 if name == "limit" else failures + 2,
                reservationAttempts=failures + int(success),
                actions={"invoke.start": 1, "invoke.end": 1} if success else {"invoke.denied": 1},
            )
            if "1" in order:
                row["actions"]["revoke"] = 1
            assert final["forwarded"] == int(success)
            for field in ("forwarded", "checks", "reservationAttempts", "simulated40001"):
                try:
                    check_row(name, {**row, field: row[field] + 1})
                except ValueError as exc:
                    assert "再認可" in str(exc)
                else:
                    assert False, "[interleaving-evidence]"
        for bad in (
            {"codes": [200, 0, 409]},
            {"order": ""},
            {"actions": {}},
            {"notifications": 1},
            {"committed": []},
        ):
            with pytest.raises(ValueError, match=name):
                check_row(name, {**row, **bad})
        test = ElementTree.SubElement(suite, "testcase")
        props = ElementTree.SubElement(test, "properties")
        for field, value in (
            ("nodeid", CASES[key][0]),
            ("source_commit", "current"),
            ("interleaving", json.dumps(row)),
        ):
            ElementTree.SubElement(props, "property", name=field, value=value)
    path = tmp_path / "competition.xml"
    tree = ElementTree.ElementTree(suite)
    tree.write(path)
    assert collect(path, "current")["results"].keys() == SCHEDULES.keys()
    with pytest.raises(ValueError, match="SHA"):
        collect(path, "previous")
    suite.remove(suite[0])
    tree.write(path)
    with pytest.raises(ValueError, match="未実行"):
        collect(path, "current")


def test_previous_deployment():
    """比較元の配備と公開タグ・E2Eが完了した実行だけを採り、直近の失敗を古い成功で補わない。"""
    from tests.recovery.deployment import previous_release

    row = {
        "head_repository": {"full_name": "test/catalog"},
        "event": "push",
        "head_branch": "main",
        "path": ".github/workflows/deploy.yml",
        "head_sha": "a" * 40,
        "id": 1,
        "conclusion": "success",
    }
    current = dict(row, id=2, head_sha="b" * 40)
    runs = [
        row,
        current,
        dict(current, id=3, head_sha="c" * 40),
        dict(current, id=4, event="pull_request"),
    ]
    results = {"deploy": "success", "release-tags": "success", "deployed-e2e": "success"}

    def choose(changes):
        def jobs(number):
            values = results if number == 1 else results | changes
            return [{"name": k, "conclusion": v} for k, v in values.items()]

        return previous_release(runs, "test/catalog", jobs, lambda sha: sha != "c" * 40)

    assert choose({}) == {"merge": "b" * 40, "run": 2}
    assert choose({"release-tags": "skipped", "deployed-e2e": "skipped"}) == {
        "merge": "a" * 40,
        "run": 1,
    }
    for job in results:
        try:
            choose({job: "failure"})
        except ValueError as exc:
            assert "b" * 40 in str(exc)
        else:
            assert False, "[unverified-previous-release]"


def test_release_evidence():
    """新旧の全組み合わせ、承認一回、新列の保持と退避復元の記録の欠落・改変を拒否する。"""
    from tests.recovery.release_evidence import check_pair
    from tests.recovery.releases import allow_retirement, check_compatibility

    cells = dict.fromkeys(("old/old", "old/new", "new/new"), "起動・書込み")
    row = {
        "old": "027",
        "new": "029",
        "matrix": cells | {"new/old": "配備拒否・書込みなし"},
        "approval": [200, 409, 409],
        "revision": [2, 3],
        "approvedAudits": 1,
        "preserved": ["申請", "利用権", "承認根拠", "監査", "観測世代"],
        "newFields": ["observation_generation", "trigger_request_id", "trigger_window"],
        "restored": "1" * 64,
        "restarted": "2" * 64,
    }
    check_pair(row, "027", "029")
    for change in (
        {"old": "028"},
        {"matrix": cells},
        {"matrix": cells | {"new/old": "起動・書込み"}},
        {"approval": [200, 200, 409]},
        {"revision": [2, 4]},
        {"approvedAudits": 2},
        {"preserved": []},
        {"newFields": []},
        {"restored": "2" * 64},
    ):
        try:
            check_pair(row | change, "027", "029")
        except ValueError as exc:
            assert "027→029" in str(exc)
        else:
            assert False, "[release-matrix]"

    confirmed = {"reconciled": True, "switched": True, "rollback_open": False, "verified_backup": True}
    allow_retirement(**confirmed)
    for name, value in confirmed.items():
        try:
            allow_retirement(**(confirmed | {name: not value}))
        except ValueError as exc:
            assert "旧列廃止" in str(exc)
        else:
            assert False, "[early-column-retirement]"

    column = ("VARCHAR(32)", False, None)
    source = {
        "columns": {"id": column},
        "primary": ["id"],
        "indexes": [],
        "unique": [],
        "checks": [],
        "foreign": [],
    }
    check_compatibility({"assets": source}, {"assets": source})
    for change in (
        {"columns": {}},
        {"columns": {"id": column, "new": column}},
        {"primary": []},
        {"unique": [("id",)]},
    ):
        try:
            check_compatibility({"assets": source}, {"assets": source | change})
        except ValueError as exc:
            assert "assets" in str(exc)
        else:
            assert False, "[old-schema-required]"
