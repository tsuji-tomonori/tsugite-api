"""同一SHAの実行済み検査式と観測値を照合し、誤りを共有するモデル・実装も独立例で検出する。"""

import ast
import json
import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from packages.tools.design.formal_changes import git
from packages.tools.design.obligation_trace import ADMIN, HANDOFF, bindings
from packages.tools.testing.mutation_test import copy_sources, detected, run_test
from packages.tools.testing.requirement_evidence import property_values
from tests.support.decision_coverage import AXES, boundaries, mcdc, sequences, transition_pairs
from tests.support.decision_regression import regression
from tests.support.decision_replay import SCENARIOS
from tests.support.decision_space import approvals, classification, compositions, defects

PROBE = "packages/backend/tests/test_decision_replay.py"
PATTERN = PROBE + "::test_business_examples"
DRIVER = "tests/support/decision_replay.py"
SPEC = "tests/support/business_examples.py"
MODEL = "packages/tools/design/formal_case_model.py"
MANDATORY = {
    "observed.http == model.http",
    "observed.stored == model.stored",
    "observed.changed == model.changed",
    "observed.forwarded == model.forwarded",
    "model == expected",
}


def audit_sources(spec, driver, probe):
    """独立例の入力元、実測値の組立て、比較対象と発行する操作を限定する。"""
    example = ast.parse(spec)
    for node in ast.walk(example):
        if (
            isinstance(node, (ast.Import, ast.ImportFrom))
            and ast.unparse(node) != "from dataclasses import dataclass"
        ):
            raise ValueError("業務例に本番または共通の判定を持ち込んでいます")
        if isinstance(node, ast.Call) and ast.unparse(node.func) not in {
            "Outcome",
            "ValueError",
            "tuple",
            "outcomes.append",
            "dataclass",
        }:
            raise ValueError("業務例の期待値の出所が不明です")
    tree = ast.parse(driver)
    functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    expressions = {
        ast.unparse(n.test) for n in ast.walk(functions["compare"]) if isinstance(n, ast.Assert)
    }
    if not MANDATORY <= expressions:
        raise ValueError(f"必須検査式が欠落 {sorted(MANDATORY - expressions)}")
    code = ast.unparse(functions["grants"])
    if (
        "monkeypatch.setattr(gateway, 'dispatch', record)" not in code
        or "dispatches.append((method, endpoint))" not in code
    ):
        raise ValueError("呼出先の転送観測が固定されています")
    tests = {n.name: n for n in ast.parse(probe).body if isinstance(n, ast.FunctionDef)}
    case = tests["test_business_examples"]
    if any(isinstance(n, ast.Return) for n in ast.walk(case)):
        raise ValueError("完走前のreturnがあります")
    text = ast.unparse(case)
    required = [
        "observed = perform(operation)",
        "model = from_model(scenario)",
        "compare(request.node, claim, index, operation, predicted, observed, expected)",
        "zip(model, examples, strict=True)",
        "operation == specified",
    ]
    if not all(s in text for s in required):
        raise ValueError("入力・期待値と実測の分離が失われています")
    if "for tick in (-1, 0, 1)" not in ast.unparse(tests["test_deadline_and_grant"]):
        raise ValueError("境界入力に欠落があります")


def property_json(case, key):
    return [json.loads(value) for value in property_values(case, key)]


def read_observations(report, commit):
    inputs = defaultdict(dict)
    deadline = {}
    runs = []
    examples = {}
    visited = set()
    for case in ElementTree.parse(report).iter("testcase"):
        (node,) = property_values(case, "nodeid")
        if not node.startswith(PROBE + "::"):
            continue
        if (
            node in visited
            or property_values(case, "source_commit") != [commit]
            or any(case.find(k) is not None for k in ("failure", "skipped", "error"))
        ):
            raise ValueError(f"{node} 重複・中断・異なるSHAの結果です")
        visited.add(node)
        checked = Counter()
        for detail in property_values(case, "assertion"):
            expression, _, count = detail.split("\t")
            checked[expression] += int(count)
        if node.startswith(PATTERN):
            scenario = node.partition("[")[2].removesuffix("]")
            claim, name, expected = SCENARIOS[scenario]
            observed = property_json(case, "comparison")
            if len(observed) != len(expected) or any(checked[key] != len(expected) for key in MANDATORY):
                raise ValueError(f"{node} 必須の検査式に各段階で到達していません {checked}")
            for i, ((op, result), actual) in enumerate(zip(expected, observed, strict=True), 1):
                if (actual["位置"], actual["操作"], actual["主張"]) != (i, op, claim.identifier) or any(
                    actual[k] != asdict(result) for k in ("実測", "モデル", "業務例")
                ):
                    raise ValueError(f"{node} 業務例不一致 {i}")
            examples[scenario] = {"ケース": name, "検査式": sorted(MANDATORY), "段階": observed}
        elif node.startswith(PROBE + "::test_adjacent_transitions"):
            run = property_json(case, "transition")
            if not run or checked["observed == expected"] != len(run):
                raise ValueError(f"{node} 終端まで遷移を検査していません")
            runs.append(run)
        elif node.endswith("test_permission_influences"):
            items = property_json(case, "decision")
            if checked["actual is expected"] != len(items):
                raise ValueError("判定式未実行")
            for condition, flags, result in items:
                if tuple(flags) in inputs[condition]:
                    raise ValueError(f"{condition} 入力重複 {flags}")
                inputs[condition][tuple(flags)] = result
        elif node.endswith("test_deadline_and_grant"):
            items = property_json(case, "deadline")
            if sum(c for e, c in checked.items() if e.startswith("status ==")) != len(items) or sum(
                c for e, c in checked.items() if e.startswith("len(calls) - before ==")
            ) != len(items):
                raise ValueError("期限の応答または転送の未検査")
            for grant, tick, status in items:
                if (grant, tick) in deadline:
                    raise ValueError("期限の入力重複")
                deadline[grant, tick] = status
    if examples.keys() != SCENARIOS.keys() or len(runs) != len(sequences()):
        raise ValueError("必須業務例または遷移列の未実行")
    return {
        "実装再生": examples,
        "MC/DC": {k: mcdc(k, inputs[k]) for k in AXES},
        "境界": boundaries(deadline),
        "到達した遷移対": transition_pairs(runs),
    }


@contextmanager
def modified(path, old, new):
    original = path.read_text()
    if old == new or original.count(old) != 1:
        raise ValueError(f"{path} 単独の変更になりません")
    try:
        path.write_text(original.replace(old, new))
        yield
    finally:
        path.write_text(original)


def model_fault(workspace, claim):
    path = workspace / MODEL
    tree = ast.parse(path.read_text())
    state = next(
        v
        for obj in ast.walk(tree)
        if isinstance(obj, ast.Dict)
        for k, v in zip(obj.keys, obj.values, strict=True)
        if isinstance(k, ast.Constant) and k.value == claim.case
    )
    rows = ast.literal_eval(state)
    if claim == ADMIN:
        rows[1].update(first=False, outcome="allowed")
    else:
        rows[-1].update(outcome="allowed", forwarded=True)
    return modified(path, ast.get_source_segment(path.read_text(), state), repr(rows))


def diff_checks(workspace, claim, mutation):
    """単独と同時の欠陥を同じ再生関数に適用し、最初に失敗した式・操作・値を保存する。"""
    node = PATTERN + ("[handover]" if claim == ADMIN else "[interrupt]")
    baseline, cases = run_test(workspace, node)
    if (
        baseline.returncode
        or len(cases) != 1
        or any(cases[0].find(k) is not None for k in ("skipped", "failure", "error"))
    ):
        raise ValueError(f"{node} 正常版が成功していません {baseline.stdout[-350:]}")
    expected = property_json(cases[0], "comparison")
    index = 1 if claim == ADMIN else 3
    evidence = {}

    def check(label, marker):
        result, cases = run_test(workspace, node)
        if not detected(result.returncode, cases, node, marker):
            raise ValueError(f"{node} {label} の検出式不一致 {result.stdout[-550:]}")
        steps = property_json(cases[0], "comparison")
        if len(steps) != index or steps[:-1] != expected[: index - 1] or steps[-1]["位置"] != index:
            raise ValueError(f"{node} 最初の不一致が異なります")
        last = steps[-1]
        if (last["モデル"] == last["実測"]) != (label == "同時") or last["業務例"] != expected[
            index - 1
        ]["業務例"]:
            raise ValueError("独立した業務例または差分が失われました")
        evidence[label] = {"検査式": marker, "操作列": steps}
        return steps

    with model_fault(workspace, claim):
        check("モデルのみ", "model-http")
    with modified(workspace / mutation.source, mutation.before, mutation.after):
        steps = check("実装のみ", "model-http")
        with model_fault(workspace, claim):
            check("同時", "independent-example")
    if claim == HANDOFF:
        evidence["回帰試験"] = regression(workspace, steps, mutation)
    return evidence


def build(report, output):
    commit = git("rev-parse", "HEAD").strip()
    audit_sources(*(Path(p).read_text() for p in (SPEC, DRIVER, PROBE)))
    quality = {
        "全条件": classification(),
        "決定表": compositions(),
        "承認の到達例": approvals(),
        "業務上の矛盾": [],
        "未解決時の参照先": "https://github.com/tsuji-tomonori/tsugite-api/issues/301",
        "検出力の反例": defects(),
    }
    observations = read_observations(report, commit)
    data = json.loads(output.read_text())
    if data["commit"] != commit:
        raise ValueError("再生と観測のSHAが異なります")
    with TemporaryDirectory() as tmp:
        workspace = Path(tmp)
        copy_sources(workspace)
        for claim, mutation in bindings().values():
            item = data["claims"][claim.identifier]
            item["差分検出"] = diff_checks(workspace, claim, mutation)
            item["モデルとの照合"] = [
                ex
                for ex in observations["実装再生"].values()
                if ex["段階"][0]["主張"] == claim.identifier
            ]
    data["decisions"] = {**quality, **observations}
    if git("rev-parse", "HEAD").strip() != commit:
        raise ValueError("検証中に実装が変化しました")
    output.write_text(json.dumps(data, ensure_ascii=False) + "\n")
    print(
        f"{len(quality['全条件'])}条件、{quality['決定表']['入力数']}入力、{len(observations['到達した遷移対'])}遷移対、差分検出6件を確認しました"
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
