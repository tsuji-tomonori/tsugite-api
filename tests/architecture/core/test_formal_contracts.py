"""要件の各方針が実在の検査につながり、Quintに孤立したケースが残らないことを確認する。"""

import os
import re
from fnmatch import fnmatchcase
from pathlib import Path

import yaml

from packages.tools.design.formal_case_model import CASES
from packages.tools.design.requirement_model import REQUIREMENTS
from packages.tools.design.requirement_terms import VOCABULARY
from packages.tools.design.requirements import TERM, parse_requirement
from packages.tools.testing.requirement_evidence import replay_functions

from .project import ROOT

FORMAL = ROOT / "tests/formal"


def test_formal_requirement_coverage():
    """各方針から実在する受入テストや再生ケースを参照し、モデルの全ケースを使用する。"""
    cases = CASES
    drivers = replay_functions(ROOT)
    assert set(drivers) == {path.stem for path in FORMAL.glob("*.qnt")}
    used = set()
    formal_nodes = set()
    business_nodes = set()
    report = [
        "# 用語・要件から検証方法をたどる",
        "",
        "用語は共通語彙と要件から取得する。各行の方針と検証範囲を併せて確認する。",
    ]
    term_sources = {}
    dictionary = VOCABULARY
    nested = {
        p.relative_to(FORMAL).as_posix()
        for p in FORMAL.rglob("*.qnt")
        if p.parent != FORMAL and "node_modules" not in p.parts
    }
    referenced = set()
    for declaration in sorted(REQUIREMENTS, key=lambda item: item.path):
        path = ROOT / "docs/requirements/items" / declaration.path
        requirement = parse_requirement(path, declaration.render())
        body = requirement.body
        terms = requirement.terms | (set(TERM.findall(body)) & dictionary.keys())
        for pattern in re.findall(r"^<!-- 形式モデル (\S+) -->$", body, re.MULTILINE):
            matches = {name for name in nested if fnmatchcase(name, pattern)}
            assert matches, (path, pattern)
            referenced.update(matches)
        for term in terms:
            term_sources.setdefault(term, []).append(requirement.identifier)
        report.extend(
            [
                "",
                f"## {requirement.identifier}　{requirement.title}",
                "",
                "用語　" + "、".join(sorted(terms)),
            ]
        )
        _, tests = body.split("## 決めた方針\n", 1)[1].split("### 受入テスト", 1)
        nodes = {
            line.split(chr(96))[1] for line in tests.splitlines() if line.startswith("- 受入テスト ")
        }
        for condition in declaration.conditions:
            assert condition.key, (path, "受入条件の識別子がありません")
            report.extend(["", f"### {condition.key}", "", condition.text, ""])
            for observation in condition.observations:
                reason = observation.expected
                for ref in observation.targets:
                    if observation.method == "Quint":
                        assert ref in cases, (path, ref)
                        for driver in drivers[ref.split(".")[0]]:
                            assert driver in nodes, (path, ref, driver, "再生先の受入テストがありません")
                            formal_nodes.add((ref, driver))
                            report.append(f"- `{ref}` → `{driver}`　{reason}")
                        used.add(ref)
                    else:
                        matches = sorted(node for node in nodes if node.endswith("::" + ref))
                        assert matches, (path, ref)
                        business_nodes.update(matches)
                        report.extend(f"- `{node}`　{reason}" for node in matches)
    assert referenced == nested, nested - referenced
    assert used == set(cases), f"要件に対応しないケース: {set(cases) - used}"
    report.extend(
        [
            "",
            f"形式ケースと再生先の組合せ　{len(formal_nodes)}件",
            f"実装検証に指定したテスト関数　{len(business_nodes)}件（重複を除く）",
        ]
    )
    if destination := os.getenv("FORMAL_COVERAGE_REPORT"):
        index = ["", "## 用語索引", ""]
        index.extend(
            f"- **{term}**　" + "／".join(titles) for term, titles in sorted(term_sources.items())
        )
        Path(destination).write_text("\n".join(report + index) + "\n", encoding="utf-8")


def test_verify_runs_models_and_replays():
    """Verifyが一覧と操作列を再生成し、モデル検査・実装再生と証跡の保存を毎回実行する。"""
    workflow = yaml.load((ROOT / ".github/workflows/check.yml").read_text(), Loader=yaml.BaseLoader)
    jobs = workflow["jobs"]
    formal = jobs["formal"]
    assert "if" not in formal and "needs" not in formal and "needs" not in jobs["plan"]
    assert any(
        step.get("run") == "bash tests/formal/check.sh" and "if" not in step for step in formal["steps"]
    )
    artifact = next(
        step["with"]
        for step in formal["steps"]
        if step.get("with", {}).get("name") == "formal-verification"
    )
    assert {
        "artifacts/formal/replay.xml",
        "artifacts/formal/business-traceability.md",
        "artifacts/formal/classification.md",
        "artifacts/formal/requirement-quality.md",
        "artifacts/formal/verification.md",
        "docs/generated/formal/domains.md",
        "packages/tools/design/formal_case_model.py",
        "tests/formal/*.qnt",
    } <= set(artifact["path"].splitlines())
    assert "tests/formal/cases.py" not in artifact["path"].splitlines()
    aggregate = jobs["test"]
    assert "formal" in aggregate["needs"]
    steps = aggregate["steps"]
    gate = next(step for step in steps if "FORMAL_RESULT" in step.get("env", {}))
    assert gate["env"]["FORMAL_RESULT"] == "${{ needs.formal.result }}"
    assert 'test "$FORMAL_RESULT" = success' in gate["run"]
    restore = next(
        i for i, s in enumerate(steps) if s.get("with", {}).get("name") == "formal-verification"
    )
    copy = next(
        i
        for i, s in enumerate(steps)
        if "formal-verification/artifacts/formal/replay.xml" in s.get("run", "")
    )
    evidence = next(
        i for i, s in enumerate(steps) if "--replay artifacts/formal/replay.xml" in s.get("run", "")
    )
    assert restore < copy < evidence
    script = (FORMAL / "check.sh").read_text()
    for command in (
        'python3 tests/formal/document.py --quint "$quint" --check',
        "-m tests.formal.generate",
        'FORMAL_CLASSIFICATION_REPORT="$out/classification.md"',
        'BUSINESS_TRACEABILITY_REPORT="$out/business-traceability.md"',
        'FORMAL_QUALITY_REPORT="$out/requirement-quality.md"',
        "--backend=tlc --invariant=safe",
        "packages/backend/tests/test_quint",
        "packages.tools.testing.formal_verification",
    ):
        assert command in script
