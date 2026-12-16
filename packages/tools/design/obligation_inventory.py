"""全受入条件に対する検証方式と双方向追跡の登録範囲を照合する。"""

import json
from collections import Counter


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


def current_inventory():
    """Python要件正本と既存の検証登録から出力する。"""
    from packages.tools.design.cross_layer_refinement import OBLIGATIONS
    from packages.tools.design.obligation_trace import CLAIMS
    from packages.tools.design.requirement_formalization import formalizations
    from packages.tools.design.requirement_model import REQUIREMENTS

    roster = tuple(
        f"{requirement.identifier}/{condition.key}"
        for requirement in REQUIREMENTS
        for condition in requirement.conditions
    )
    layers: dict[str, list[str]] = {}
    for layer in OBLIGATIONS:
        for case in layer.formal_cases:
            layers.setdefault(case, []).append(layer.identifier)
    return inventory(
        roster,
        ((item.identifier, item.kind, item.targets) for item in formalizations()),
        ((claim.condition, claim.identifier, claim.case) for claim in CLAIMS),
        layers,
    )


if __name__ == "__main__":
    print(json.dumps(current_inventory(), ensure_ascii=False, indent=2))
