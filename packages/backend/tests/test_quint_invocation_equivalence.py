"""配布する認可規則の観測可能な入力を限定し、独立した要件と両方向で照合する。"""

import json
from hashlib import sha256
from itertools import product
from pathlib import Path

import pytest
from app.authorization import invocation, policy
from cedarpy import PolicySet, is_authorized, policies_to_json_str, validate_policies

from tests.support.quint import CASES, decisions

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


def attribute(variable, name):
    return {".": {"left": {"Var": variable}, "attr": name}}


INVOCATION_ATOMS = [attribute("context", field) for field in FIELDS]
PORTAL_ATOMS = [
    *(attribute("principal", name) for name in ("admin", "leader", "auditor", "interest", "provider")),
    attribute("context", "publication"),
    {"contains": {"left": attribute("principal", "owners"), "right": attribute("context", "owner")}},
]


def check_expression(expr, atoms):
    if expr in atoms or (set(expr) == {"Value"} and isinstance(expr["Value"], bool)):
        return
    operands = {
        "!": ("arg",),
        "&&": ("left", "right"),
        "||": ("left", "right"),
        "if-then-else": ("if", "then", "else"),
    }
    if len(expr) == 1:
        op, value = next(iter(expr.items()))
        if op in operands and set(value) == set(operands[op]):
            for child in value.values():
                check_expression(child, atoms)
            return
    raise ValueError(f"全称照合の対象外のCedar式です: {expr}")


def distributed_rules(source, schema, principal, resource, actions, atoms):
    parsed = json.loads(policies_to_json_str(source))
    if parsed.get("templates") or parsed.get("templateLinks"):
        raise ValueError("静的規則以外の認可は未検証です")
    seen = set()
    for rule in parsed["staticPolicies"].values():
        scope = rule["action"]
        action = scope.get("entity", {}).get("id")
        if (
            rule["principal"] != {"op": "is", "entity_type": principal}
            or rule["resource"] != {"op": "is", "entity_type": resource}
            or scope != {"op": "==", "entity": {"type": "Action", "id": action}}
            or action not in actions
        ):
            raise ValueError(f"要件の主体型・操作・資源型から外れています: {rule}")
        seen.add(action)
        if rule["effect"] not in {"permit", "forbid"}:
            raise ValueError(f"未検証の効果です: {rule['effect']}")
        for condition in rule["conditions"]:
            if condition["kind"] not in {"when", "unless"}:
                raise ValueError(f"未検証の条件です: {condition}")
            check_expression(condition["body"], atoms)
    if seen != actions:
        raise ValueError(f"配布物に認可規則がない操作です: {actions - seen}")
    if not validate_policies(source, schema).validation_passed:
        raise ValueError("配布用スキーマと認可規則が一致しません")
    return PolicySet.from_str(source)


def invocation_cases(source):
    rules = distributed_rules(
        source, invocation.SCHEMA, "Caller", "Product", {"invoke"}, INVOCATION_ATOMS
    )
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


def portal_cases(source):
    states = [history[-1] for name, history in CASES.items() if name.startswith("portalaccess.")]
    actions = {state["operation"] for state in states}
    assert len(states) == len(actions) and actions == set(policy.PORTAL)
    rules = distributed_rules(source, policy.SCHEMA, "User", "Portal", actions, PORTAL_ATOMS)
    checked = 0
    for state in states:
        for _, flags, expected_result in decisions(state):
            owners = [
                owner
                for role, owner in (("targetOwner", "対象"), ("otherOwner", "別組織"))
                if role in flags
            ]
            user = {
                "uid": {"type": "User", "id": "利用者"},
                "attrs": {
                    "owners": owners,
                    "provider": bool(owners),
                    "interest": bool({"scope", "admin"} & flags),
                    **{name: name in flags for name in ("admin", "leader", "auditor")},
                },
                "parents": [],
            }
            request = {
                "principal": user["uid"],
                "action": {"type": "Action", "id": state["operation"]},
                "resource": {"type": "Portal", "id": "対象ポータル"},
                "context": {"owner": "対象", "publication": "publication" in flags},
            }
            result = is_authorized(request, rules, [user], policy.SCHEMA)
            assert not result.diagnostics.errors, (request, user, result.diagnostics.errors)
            if result.allowed != expected_result:
                difference = "過剰許可" if result.allowed else "不足許可"
                raise AssertionError(f"{difference}: {request} {user}")
            checked += 1
    return checked


def test_distributed_portal_matches_requirement(request):
    """ポータルの属性射影に含まれる全状態と実配布ポリシーを照合し、再現用の入力とハッシュを残す。"""
    folder = Path(policy.__file__).parent
    assert {path.stem for path in folder.glob("*.cedar")} == {"portal", "invocation"}
    source = (folder / "portal.cedar").read_bytes()
    checked = portal_cases(source.decode())
    request.node.user_properties.extend(
        [
            ("要件", "REQ-025"),
            ("配布ポリシーSHA256", sha256(source).hexdigest()),
            ("配布スキーマSHA256", sha256(policy.SCHEMA_TEXT.encode()).hexdigest()),
            ("形式モデルSHA256", sha256(MODEL.with_name("portalaccess.qnt").read_bytes()).hexdigest()),
            ("参照規則SHA256", sha256(Path(__file__).read_bytes()).hexdigest()),
            ("探索範囲", f"認証済み主体・所有と閲覧範囲を射影したポータル入力{checked}通り"),
        ]
    )


def test_portal_equivalence_detects_changed_rule_and_unmodelled_inputs():
    """許可の追加・拒否の優先・モデルで観測できない属性参照を識別する。"""
    source = Path(policy.__file__).with_name("portal.cedar").read_text()
    scope = 'principal is User, action == Action::"admin", resource is Portal'
    with pytest.raises(AssertionError, match="過剰許可"):
        portal_cases(source + f"\npermit({scope});")
    with pytest.raises(AssertionError, match="不足許可"):
        portal_cases(source + f"\nforbid({scope});")
    with pytest.raises(ValueError, match="対象外"):
        portal_cases(source + f'\npermit({scope}) when {{ context.owner == "対象" }};')
