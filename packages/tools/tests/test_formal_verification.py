"""形式再生の欠落・付替え・省略・古い証跡を個別に拒否する。"""

from pathlib import Path
from xml.etree import ElementTree

from packages.tools.design.formal_case_generation import generate_cases
from packages.tools.testing.formal_verification import (
    MUTATION_OBLIGATIONS,
    formal_models,
    proof_log_name,
    render,
    validate,
)
from packages.tools.testing.requirement_evidence import replay_functions

ROOT = Path(__file__).resolve().parents[3]
COMMIT = "a" * 40


def replay_report(tmp_path: Path) -> Path:
    suite = ElementTree.Element("testsuite")
    drivers = replay_functions(ROOT)
    for plan in generate_cases():
        for driver in drivers[plan.domain]:
            case = ElementTree.SubElement(suite, "testcase", name=plan.identifier)
            properties = ElementTree.SubElement(case, "properties")
            node = f"{driver}[{plan.identifier}]"
            values = (
                ("nodeid", node),
                ("assertion", "expected == actual\t\t1"),
                ("formal_case_id", plan.identifier),
                ("formal_seed", str(plan.seed)),
                ("formal_model_sha", plan.model_sha),
                ("formal_expected_sha", plan.expected_sha),
                ("formal_implementation_sha", COMMIT),
                ("formal_exploration", f"named-trace:{len(plan.steps)}/{len(plan.steps)}"),
            )
            for name, value in values:
                ElementTree.SubElement(properties, "property", name=name, value=value)
            for index in range(1, len(plan.steps)):
                ElementTree.SubElement(properties, "property", name="observation", value=f"操作{index}")
    report = tmp_path / "replay.xml"
    ElementTree.ElementTree(suite).write(report, encoding="utf-8", xml_declaration=True)
    return report


def parsed(
    report: Path,
) -> tuple[ElementTree.ElementTree[ElementTree.Element[str]], list[ElementTree.Element[str]]]:
    tree = ElementTree.parse(report)
    return tree, list(tree.iter("testcase"))


def test_complete_replay_and_mutation_scope_passes(tmp_path: Path) -> None:
    """全再生先と7種の必須非等価変異を一つの決定的な証跡にする。"""
    result = validate(replay_report(tmp_path), commit=COMMIT)
    assert not result.errors
    assert result.cases == 65 and result.domains == 35 and result.states == 409
    assert result.mutations == len(MUTATION_OBLIGATIONS) == 7
    output = render(result)
    assert "未検証・不一致\n\nなし" in output and "コマンド" not in output


def test_replay_rejects_deleted_test(tmp_path: Path) -> None:
    """形式ケースに対応するテストを一件削除しても合格にしない。"""
    report = replay_report(tmp_path)
    root = ElementTree.parse(report).getroot()
    root.remove(root[0])
    ElementTree.ElementTree(root).write(report, encoding="utf-8", xml_declaration=True)
    assert any("再生先の欠落" in error for error in validate(report, commit=COMMIT).errors)


def test_replay_rejects_unrelated_reassignment(tmp_path: Path) -> None:
    """成功した別ケースへ形式ケースIDを付け替えても合格にしない。"""
    report = replay_report(tmp_path)
    tree, records = parsed(report)
    first, second = records[:2]
    a = first.find("./properties/property[@name='formal_case_id']")
    b = second.find("./properties/property[@name='formal_case_id']")
    assert a is not None and b is not None
    a.set("value", b.get("value", ""))
    tree.write(report, encoding="utf-8", xml_declaration=True)
    assert any("付け替え" in error for error in validate(report, commit=COMMIT).errors)


def test_replay_rejects_skip(tmp_path: Path) -> None:
    """再生ケースをskipしても実行済みにしない。"""
    report = replay_report(tmp_path)
    tree, records = parsed(report)
    first = records[0]
    ElementTree.SubElement(first, "skipped")
    tree.write(report, encoding="utf-8", xml_declaration=True)
    assert any("成功していない" in error for error in validate(report, commit=COMMIT).errors)


def test_replay_rejects_assertion_removal(tmp_path: Path) -> None:
    """実行アサーションを削除した再生証跡を合格にしない。"""
    report = replay_report(tmp_path)
    tree, records = parsed(report)
    first = records[0]
    properties = first.find("properties")
    assertion = first.find("./properties/property[@name='assertion']")
    assert properties is not None and assertion is not None
    properties.remove(assertion)
    tree.write(report, encoding="utf-8", xml_declaration=True)
    assert any("アサーション" in error for error in validate(report, commit=COMMIT).errors)


def test_replay_rejects_observation_removal(tmp_path: Path) -> None:
    """操作直後の観測を一件削除した再生証跡を合格にしない。"""
    report = replay_report(tmp_path)
    tree, records = parsed(report)
    first = records[0]
    properties = first.find("properties")
    observation = first.find("./properties/property[@name='observation']")
    assert properties is not None and observation is not None
    properties.remove(observation)
    tree.write(report, encoding="utf-8", xml_declaration=True)
    assert any("観測" in error for error in validate(report, commit=COMMIT).errors)


def test_replay_rejects_truncated_trace(tmp_path: Path) -> None:
    """完走数を短くした操作列を合格にしない。"""
    report = replay_report(tmp_path)
    tree, records = parsed(report)
    prop = records[0].find("./properties/property[@name='formal_exploration']")
    assert prop is not None
    prop.set("value", "named-trace:1/2")
    tree.write(report, encoding="utf-8", xml_declaration=True)
    assert any("打ち切" in error for error in validate(report, commit=COMMIT).errors)


def test_replay_rejects_stale_commit(tmp_path: Path) -> None:
    """以前の実装コミットで作った証跡を再利用できない。"""
    report = replay_report(tmp_path)
    tree, records = parsed(report)
    prop = records[0].find("./properties/property[@name='formal_implementation_sha']")
    assert prop is not None
    prop.set("value", "b" * 40)
    tree.write(report, encoding="utf-8", xml_declaration=True)
    assert any("古い実装コミット" in error for error in validate(report, commit=COMMIT).errors)


def test_replay_rejects_omitted_proof(tmp_path: Path) -> None:
    """有限モデルの証明ログを一件省略しても合格にしない。"""
    report = replay_report(tmp_path)
    proof_dir = tmp_path / "proofs"
    proof_dir.mkdir()
    models = formal_models()
    for model in models:
        (proof_dir / proof_log_name(model)).write_text("verified\n", encoding="utf-8")
    (proof_dir / proof_log_name(models[0])).unlink()
    assert any(
        "証明ログ" in error for error in validate(report, commit=COMMIT, proof_dir=proof_dir).errors
    )


def test_sampled_trace_rejects_inconsistent_provenance(tmp_path):
    """追加探索の完走結果を受理し、種・版・期待値・観測・実行結果が異なる場合は理由を識別する。"""
    from copy import deepcopy

    report = replay_report(tmp_path)
    tree, records = parsed(report)
    case = deepcopy(records[0])
    properties = case.find("properties")
    assert properties is not None
    fields = {prop.attrib["name"]: prop for prop in properties}
    baseline = fields["formal_case_id"].get("value", "")
    domain = baseline.split(".")[0]
    sampled = f"{domain}.seed29-1"
    fields["formal_seed"].set("value", "29")
    fields["formal_case_id"].set("value", sampled)
    driver = fields["nodeid"].get("value", "").split("[")[0]
    fields["nodeid"].set("value", f"{driver}[{sampled}]")
    tree.getroot().append(case)

    def errors():
        tree.write(report, encoding="utf-8")
        return "\n".join(validate(report, commit=COMMIT).errors)

    assert errors() == ""
    for name, wrong, reason in (
        ("formal_seed", "11", "探索seed"),
        ("formal_model_sha", "0" * 64, "探索モデルSHA"),
        ("formal_expected_sha", "abc", "探索期待値SHA"),
        ("formal_exploration", "named-trace:1/2", "途中で打ち切"),
        ("formal_exploration", "named-trace:423/423", "操作直後の観測"),
        ("formal_implementation_sha", "b" * 40, "古い実装コミット"),
        ("nodeid", "unrelated::driver", "正本に接続しない探索"),
    ):
        original = fields[name].attrib["value"]
        fields[name].set("value", wrong)
        assert reason in errors()
        fields[name].set("value", original)
    properties.remove(fields["assertion"])
    ElementTree.SubElement(case, "skipped")
    error = errors()
    assert "成功していない探索" in error and "探索で実行したアサーション" in error
    tree.getroot().extend((deepcopy(case), deepcopy(records[0])))
    error = errors()
    assert "探索証跡が重複" in error and "再生証跡が重複" in error


def test_verification_command_writes_failure_reason_and_returns_error(tmp_path, monkeypatch, capsys):
    """証跡未作成・破損時に出力先へ理由を残し、呼出元への終了値も失敗とする。"""
    import sys

    from packages.tools.testing import formal_verification as verification

    output, report = tmp_path / "result" / "verification.md", tmp_path / "broken.xml"
    report.write_text("<testsuite")
    monkeypatch.setattr(
        sys, "argv", ["formal", "--report", str(report), "--output", str(output), "--commit", COMMIT]
    )
    assert verification.main() == 1
    assert "再生JUnitを読み込めません" in capsys.readouterr().err
    assert "再生JUnitを読み込めません" in output.read_text() and COMMIT in output.read_text()
    valid = replay_report(tmp_path)
    report.write_bytes(valid.read_bytes())
    assert verification.main() == 0
    assert "未検証・不一致\n\nなし" in output.read_text()


def test_mandatory_mutation_catalog_rejects_ambiguity_and_wrong_layer(tmp_path, monkeypatch):
    """必須変異の重複、誤った層、存在しない対象をそれぞれ証跡に明記する。"""
    from dataclasses import replace

    from packages.tools.testing import formal_verification as verification

    wanted = {item.mutation for item in MUTATION_OBLIGATIONS}
    entries = [m for m in verification.MUTATIONS if m.name in wanted]
    first, second, third, *others = entries
    monkeypatch.setattr(
        verification,
        "MUTATIONS",
        (first, first, replace(second, layer="other"), replace(third, source="missing.py"), *others),
    )
    errors = validate(replay_report(tmp_path), commit=COMMIT).errors
    assert len(errors) == 3
    assert any("一意に特定" in error for error in errors)
    assert any("必須変異層が不正" in error for error in errors)
    assert any("変異元または検出テスト" in error for error in errors)
