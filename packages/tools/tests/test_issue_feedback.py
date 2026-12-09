"""変更前後のJUnitからIssueの修正候補を評価する手順を検証する。"""

import pytest

from packages.tools.testing.issue_feedback import evaluate, main, outcomes


def test_accepts_shared_reproduction(tmp_path, capsys):
    """二件のIssueが同じ失敗から回復し、既存の成功を維持する候補だけを採用する。"""
    xml = (
        '<testsuite><testcase><properties><property name="nodeid" value="target"/></properties>'
        '{result}</testcase><testcase><properties><property name="nodeid" value="keep"/>'
        "</properties></testcase></testsuite>"
    )
    base, candidate = tmp_path / "base.xml", tmp_path / "next.xml"
    base.write_text(xml.format(result="<failure/>"))
    candidate.write_text(xml.format(result=""))
    args = [str(base), str(candidate), "--issue", "119", "target", "--issue", "120", "target"]
    assert main(args) == 0
    output = capsys.readouterr().out
    assert "#119 target" in output and "#120 target" in output and "1件の成功" in output
    candidate.write_text(xml.format(result="<skipped/>"))
    assert main(args) == 1
    assert "#119・#120 target: failure → skipped" in capsys.readouterr().out


def test_rejects_lost_success():
    """対象が直っても元の成功が失敗や未実行になった場合は候補を棄却する。"""
    before = {"fix": "failure", "keep": "pass", "other": "pass"}
    result = evaluate(before, {"fix": "pass", "other": "failure"}, [["119", "fix"]])
    assert len(result) == 2
    assert "keep: pass → missing" in result[0] and "other: pass → failure" in result[1]


def test_requires_comparable_observations(tmp_path):
    """再現失敗・既存の成功・一意なケース識別子が欠ける証跡を拒否する。"""
    assert evaluate({"a": "error"}, {"a": "pass"}, [["1", "a"]])
    assert evaluate({"a": "failure"}, {"a": "pass"}, [["1", "a"]])
    with pytest.raises(ValueError, match="番号"):
        evaluate({}, {}, [["0", "a"]])
    report = tmp_path / "report.xml"
    for data in (
        "<testsuite/>",
        "<testsuite><testcase/></testsuite>",
        "<testsuite>" + '<testcase><properties><property name="nodeid" value="a"/>'
        "</properties></testcase>" * 2 + "</testsuite>",
    ):
        report.write_text(data)
        with pytest.raises(ValueError, match="実行記録|一意"):
            outcomes(report)
    report.write_text("<")
    with pytest.raises(SystemExit, match="2"):
        main([str(report), str(report), "--issue", "1", "a"])


def test_requires_observed_assertion(tmp_path, capsys):
    """修正前に指定した観測点のアサーションだけが失敗したときに修正候補を採用する。"""
    suite = (
        '<testsuite><testcase><properties><property name="nodeid" value="target"/></properties>'
        '{outcome}</testcase><testcase><properties><property name="nodeid" value="keep"/>'
        "</properties></testcase></testsuite>"
    )
    base, candidate = tmp_path / "base.xml", tmp_path / "next.xml"
    candidate.write_text(suite.format(outcome=""))
    args = [str(base), str(candidate), "--issue", "316", "target", "approval.denied"]
    base.write_text(suite.format(outcome='<failure message="AssertionError: [approval.denied] 状態"/>'))
    assert main(args) == 0
    assert "approval.denied" in capsys.readouterr().out
    for outcome in (
        '<failure message="AssertionError: [approval.pending] 状態"/>',
        '<failure message="TimeoutError: [approval.denied]"/>',
        '<failure message="AssertionError: [approval.denied.extra]"/>',
        "<failure/>",
        "<error/>",
        "<skipped/>",
    ):
        base.write_text(suite.format(outcome=outcome))
        assert main(args) == 1, "[junit.failure-observation] 誤った失敗理由を採用した"
    for extra in (["--issue", "1"], ["--issue", "1", "target", "other"], ["--issue", "1", "n", "*"]):
        with pytest.raises(SystemExit, match="2"):
            main([*args, *extra])


def test_skill_comparison_requires_verdict_and_evidence(tmp_path):
    """固定課題の成功・未実行・別の失敗を区別し、根拠が違う回答も誤りにする。"""
    from packages.tools.testing.skill_comparison import examples, score

    cases = list(examples(tmp_path))
    assert [(case, expected) for case, _, expected, _ in cases] == [
        ("junit-0", True),
        ("junit-1", False),
        ("pr-0", True),
        ("pr-1", False),
    ]
    for _, _, expected, evidence in cases:
        assert score({"accepted": expected, "evidence": evidence}, expected, evidence)
        assert not score({"accepted": not expected, "evidence": evidence}, expected, evidence)
        assert not score({"accepted": expected, "evidence": ""}, expected, evidence)
        assert not score(None, expected, evidence)


def test_skill_comparison_records_paired_trials(tmp_path, monkeypatch):
    """各課題を同じ予算・シードで比較し、解析不能な回答を誤答として記録する。"""
    import io
    import json
    import sys
    from unittest.mock import Mock

    from packages.tools.testing import skill_comparison

    monkeypatch.setattr(skill_comparison, "REVISION", "HEAD")
    output = tmp_path / "trials.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "comparison",
            "--port",
            "1",
            "--model",
            "fixture",
            "--weights-sha256",
            "abc",
            "--runner-version",
            "fixture",
            "--output",
            str(output),
        ],
    )
    client = Mock()
    requests = []

    def reply(request, timeout):
        payload = json.loads(request.data)
        requests.append(payload)
        content = '{"accepted":true,"evidence":"success"}' if payload["seed"] == 11 else "?"
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())

    client.open.side_effect = reply
    monkeypatch.setattr(skill_comparison, "build_opener", lambda proxy: client)
    skill_comparison.main()
    result = json.loads(output.read_text())
    trials = result["trials"]
    assert len(trials) == len(requests) == 16
    assert {(r["case"], r["seed"], r["skills"]) for r in trials} == {
        (case, seed, enabled)
        for case in ("junit-0", "junit-1", "pr-0", "pr-1")
        for seed in (11, 29)
        for enabled in (False, True)
    }
    for index in range(0, len(requests), 2):
        first, second = requests[index : index + 2]
        assert first["messages"][1] == second["messages"][1]
        assert first["messages"][0] != second["messages"][0]
        assert first["seed"] == second["seed"]
        assert first["max_tokens"] == second["max_tokens"] == result["max_tokens"]
    assert [r["case"] for r in trials if r["correct"]] == ["pr-0", "pr-0"]
