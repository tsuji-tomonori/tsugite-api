"""全受入条件に対する検証方式と双方向追跡の登録範囲を照合する。"""

import json
from collections import Counter, defaultdict
from pathlib import Path

from packages.tools.design.cross_layer_refinement import OBLIGATIONS
from packages.tools.design.formal_case_generation import generate_cases
from packages.tools.design.obligation_trace import CLAIMS, ROOT
from packages.tools.design.requirement_formalization import formalizations
from packages.tools.design.requirement_model import REQUIREMENTS
from packages.tools.testing.requirement_evidence import replay_functions


def inventory(roster, classifications, claims, layers):
    """独立した名簿と登録を照合し、証明や実測の成否は宣言しない。"""
    expected = Counter(roster)
    if not expected or any(count != 1 for count in expected.values()):
        raise ValueError("受入条件の名簿が空または重複しています")
    methods = {}
    for identifier, kind, targets in classifications:
        if identifier not in expected or identifier in methods:
            raise ValueError(f"{identifier}: 孤立または重複した検証分類")
        if not kind or not targets:
            raise ValueError(f"{identifier}: 検証分類が未定義")
        methods[identifier] = (kind, targets)
    if missing := sorted(expected.keys() - methods.keys()):
        raise ValueError(f"検証分類が未定義: {missing}")

    forward: dict[str, list[str]] = {identifier: [] for identifier in expected}
    reverse = {}
    for identifier, claim, case in claims:
        if identifier not in expected or claim in reverse:
            raise ValueError(f"{claim}: 孤立または重複した追跡")
        if case not in methods[identifier][1]:
            raise ValueError(f"{claim}: 検証分類とモデルの参照が一致しません")
        forward[identifier].append(claim)
        reverse[claim] = identifier

    rows = []
    for identifier, (kind, targets) in sorted(methods.items()):
        registrations = sorted(forward[identifier])
        rows.append(
            {
                "condition": identifier,
                "method": kind,
                "targets": list(targets),
                "cross_layer_obligations": sorted(
                    {layer for target in targets for layer in layers.get(target, ())}
                ),
                "claim_ids": registrations,
                "trace_registration": "registered" if registrations else "unregistered",
            }
        )
    return {"conditions": rows, "claim_to_condition": dict(sorted(reverse.items()))}


def assertions(requirements=REQUIREMENTS, focus=CLAIMS):
    """同一関数の再利用を許し、各観測を条件IDと既存の検証先で一意にする。"""
    drivers = replay_functions(ROOT)
    plans = {plan.identifier: plan for plan in generate_cases()}
    special = {claim.identifier: claim for claim in focus}
    layers = defaultdict(list)
    for layer in OBLIGATIONS:
        for case in layer.formal_cases:
            layers[case].append(layer)
    result = {}
    for item in requirements:
        tests = {
            line.split("`")[1]
            for line in item.acceptance.splitlines()
            if line.startswith("- 受入テスト ")
        }
        for condition in item.conditions:
            key = f"{item.identifier}/{condition.key}"
            for observation in condition.observations:
                for target in observation.targets:
                    identity = f"{key}/{target}"
                    if identity in result:
                        raise ValueError(f"{identity}: 検証義務が重複しています")
                    claim = special.pop(identity, None)
                    plan = plans.get(target)
                    if observation.method == "Quint":
                        if not plan or not drivers.get(plan.domain):
                            raise ValueError(f"{identity}: 有限モデルまたは再生先がありません")
                        functions = set(drivers[plan.domain])
                        nodes = sorted(f"{node}[{target}]" for node in functions)
                    else:
                        functions = {t for t in tests if t.endswith(f"::{target}")}
                        nodes = sorted(functions)
                        if len(nodes) != 1:
                            raise ValueError(f"{identity}: 検査関数を一意に特定できません")
                    if not functions <= tests:
                        raise ValueError(f"{identity}: 受入テストへの対応がありません")
                    assumptions = [a for layer in layers[target] for a in layer.assumptions]
                    if claim:
                        if not claim.assumptions.strip() or not claim.assertions:
                            raise ValueError(f"{identity}: 仮定または必須検査式がありません")
                        assumptions.append(claim.assumptions)
                    if plan:
                        assumptions.append("固定した初期状態と有限の操作列を合成データで再生する")
                    else:
                        assumptions.append("指定されたテストの入力、環境、観測時点に限る")
                    result[identity] = {
                        "condition": key,
                        "policy": condition.text,
                        "method": observation.method,
                        "target": target,
                        "tests": nodes,
                        "precondition": claim.precondition
                        if claim
                        else (plan.steps[0].expected if plan else item.title),
                        "expected": observation.expected,
                        "success": claim.success if claim else observation.expected,
                        "refusal": claim.refusal
                        if claim
                        else (
                            [
                                step.expected
                                for step in plan.steps
                                if step.expected.get("outcome")
                                in {"conflict", "forbidden", "rejected", "unauthorized", "invalid"}
                            ]
                            if plan
                            else condition.text
                        ),
                        "changes": [list(step.changed) for step in plan.steps[1:]] if plan else [],
                        "assumptions": sorted(set(assumptions)),
                        "layers": [layer.identifier for layer in layers[target]],
                        "required_assertions": list(claim.assertions) if claim else [],
                        "limit": (
                            "運用実測は判断待ち。試験で実績は確定しない"
                            if observation.expected.startswith("運用実測：")
                            else "有限領域外、実サービスとモデルの一致は未証明"
                            if plan
                            else "実装観測。未実行の入力の結果は未証明"
                        ),
                        "source": f"docs/requirements/items/{Path(item.path).as_posix()}",
                    }
    if special:
        raise ValueError(f"重点条件の対応がありません: {sorted(special)}")
    return result


def current_inventory():
    """Python要件正本と検証分類を別々に集計し、主張の網羅性を照合する。"""

    roster = tuple(
        f"{requirement.identifier}/{condition.key}"
        for requirement in REQUIREMENTS
        for condition in requirement.conditions
    )
    layers: dict[str, list[str]] = {}
    for layer in OBLIGATIONS:
        for case in layer.formal_cases:
            layers.setdefault(case, []).append(layer.identifier)
    claims = assertions()
    result = inventory(
        roster,
        (
            (
                item.identifier,
                item.kind,
                tuple(dict.fromkeys(item.targets + item.implementation_targets)),
            )
            for item in formalizations()
        ),
        ((claim["condition"], key, claim["target"]) for key, claim in claims.items()),
        layers,
    )
    for row in result["conditions"]:
        if set(row["targets"]) != {claims[key]["target"] for key in row["claim_ids"]}:
            raise ValueError(f"{row['condition']}: 検証義務の選択漏れ")
    return {**result, "claims": claims}


if __name__ == "__main__":
    print(json.dumps(current_inventory(), ensure_ascii=False, indent=2))
