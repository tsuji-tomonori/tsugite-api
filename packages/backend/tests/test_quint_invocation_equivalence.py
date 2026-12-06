"""配布する商品認可が参照する値を限定し、型が合う全入力で独立した要件と照合する。"""

import json
from hashlib import sha256
from itertools import product
from pathlib import Path

import pytest
from app.authorization import invocation
from cedarpy import PolicySet, is_authorized, policies_to_json_str, validate_policies

FIELDS = ("approved", "member", "personal", "audience", "stopped")
MODEL = Path(__file__).resolve().parents[3] / "tests/formal/invocationaccess.qnt"


def expected(context):
    """利用権と公開条件に加え、所属または本人用の利用資格があり、停止されていないことを求める。"""
    return (
        context["approved"]
        and context["audience"]
        and (context["member"] or context["personal"])
        and not context["stopped"]
    )


def check_expression(expr):
    if len(expr) != 1:
        raise ValueError(f"式の構造が未検証です: {expr}")
    operation, value = next(iter(expr.items()))
    if operation == "Value" and isinstance(value, bool):
        return
    if operation == "." and value["left"] == {"Var": "context"} and value["attr"] in FIELDS:
        return
    if operation == "!":
        check_expression(value["arg"])
        return
    if operation in {"&&", "||"}:
        check_expression(value["left"])
        check_expression(value["right"])
        return
    raise ValueError(f"全称照合の対象外のCedar式です: {expr}")


def invocation_cases(source):
    parsed = json.loads(policies_to_json_str(source))
    if parsed.get("templates") or parsed.get("templateLinks") or not parsed["staticPolicies"]:
        raise ValueError("静的な商品認可の規則が必要です")
    scope = {
        "principal": {"op": "is", "entity_type": "Caller"},
        "action": {"op": "==", "entity": {"type": "Action", "id": "invoke"}},
        "resource": {"op": "is", "entity_type": "Product"},
    }
    for rule in parsed["staticPolicies"].values():
        if any(rule[key] != condition for key, condition in scope.items()):
            raise ValueError(f"要件の主体型・操作・資源型から外れています: {rule}")
        if rule["effect"] not in {"permit", "forbid"}:
            raise ValueError(f"未検証の効果です: {rule['effect']}")
        for condition in rule["conditions"]:
            if condition["kind"] not in {"when", "unless"}:
                raise ValueError(f"未検証の条件です: {condition}")
            check_expression(condition["body"])
    if not validate_policies(source, invocation.SCHEMA).validation_passed:
        raise ValueError("配布用スキーマと認可規則が一致しません")
    rules = PolicySet.from_str(source)
    permitted = 0
    for values in product((False, True), repeat=len(FIELDS)):
        context = dict(zip(FIELDS, values, strict=True))
        request = {
            "principal": {"type": "Caller", "id": "caller"},
            "action": {"type": "Action", "id": "invoke"},
            "resource": {"type": "Product", "id": "product"},
            "context": context,
        }
        result = is_authorized(request, rules, [], invocation.SCHEMA)
        if result.diagnostics.errors:
            raise ValueError(f"商品認可の評価エラー: {request} {result.diagnostics.errors}")
        if result.allowed != expected(context):
            difference = "過剰許可" if result.allowed else "不足許可"
            raise AssertionError(f"{difference}: {request}")
        permitted += int(result.allowed)
    return permitted


def test_distributed_invocation_matches_requirement(request):
    """配布規則が識別子を観測しないことを検査し、全32条件で要求とCedarの両方向を照合する。"""
    policy = Path(invocation.__file__).with_name("invocation.cedar").read_bytes()
    allowed = invocation_cases(policy.decode("utf-8"))
    assert allowed == 3
    request.node.user_properties.extend(
        [
            ("要件", "REQ-027"),
            ("配布ポリシーSHA256", sha256(policy).hexdigest()),
            ("配布スキーマSHA256", sha256(invocation.SCHEMA_TEXT.encode()).hexdigest()),
            ("形式モデルSHA256", sha256(MODEL.read_bytes()).hexdigest()),
            ("参照規則SHA256", sha256(Path(__file__).read_bytes()).hexdigest()),
            ("探索範囲", f"Caller・invoke・Productの5真偽値、32通りのうち許可{allowed}件"),
        ]
    )


def test_equivalence_rejects_overgrant_undergrant_and_unclassified_expression():
    """過剰許可・不足許可を反例付きで返し、識別子を参照する式を有限照合の範囲外として拒否する。"""
    target = 'principal is Caller, action == Action::"invoke", resource is Product'
    permit = f"permit({target});"
    forbid = f"forbid({target});"
    with pytest.raises(AssertionError, match="過剰許可"):
        invocation_cases(permit)
    with pytest.raises(AssertionError, match="不足許可"):
        invocation_cases(permit + "\n" + forbid)
    with pytest.raises(ValueError, match="対象外"):
        invocation_cases(f'permit({target}) when {{ principal == Caller::"one" }};')
