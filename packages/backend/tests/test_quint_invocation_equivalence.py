"""配布する認可規則の観測可能な入力を限定し、独立した要件と両方向で照合する。"""

import json
from dataclasses import dataclass
from hashlib import sha256
from itertools import product
from pathlib import Path

import pytest
from app.authorization import invocation, policy
from cedarpy import PolicySet, is_authorized, policies_to_json_str, validate_policies

from packages.tools.design import requirement_formalization
from packages.tools.design.requirement_formalization import (
    PORTAL_ACTIONS,
    invocation_allowed,
    portal_decisions,
)

FIELDS = ("approved", "member", "personal", "audience", "stopped")
MODEL = Path(__file__).resolve().parents[3] / "tests/formal/invocationaccess.qnt"


def expected(context):
    """利用権と公開条件に加え、所属または本人用の利用資格があり、停止されていないことを求める。"""
    return invocation_allowed(**context)


def attribute(variable, name):
    return {".": {"left": {"Var": variable}, "attr": name}}


INVOCATION_ATOMS = [attribute("context", field) for field in FIELDS]
PORTAL_ATOMS = [
    *(attribute("principal", name) for name in ("admin", "leader", "auditor", "interest", "provider")),
    attribute("context", "publication"),
    {"contains": {"left": attribute("principal", "owners"), "right": attribute("context", "owner")}},
]


@dataclass(frozen=True)
class EquivalenceCounterexample:
    """等価でない判定を同じ配布ポリシーへ再生できる形で保持する。"""

    request: dict
    entities: tuple[dict, ...]
    expected: bool
    actual: bool

    def replay(self, source, schema):
        rules = PolicySet.from_str(source)
        result = is_authorized(self.request, rules, list(self.entities), schema)
        if result.diagnostics.errors:
            raise ValueError(f"反例の再生で評価エラーになりました: {result.diagnostics.errors}")
        return result.allowed


class EquivalenceMismatch(AssertionError):
    """過剰許可または不足許可の再生可能な反例。"""

    def __init__(self, counterexample: EquivalenceCounterexample) -> None:
        self.counterexample = counterexample
        difference = "過剰許可" if counterexample.actual else "不足許可"
        super().__init__(
            f"{difference}: request={counterexample.request} entities={counterexample.entities}"
        )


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
            raise EquivalenceMismatch(
                EquivalenceCounterexample(request, (), expected(context), result.allowed)
            )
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
            ("証明結果", "配布物と独立Python規則が全入力で一致"),
            (
                "非対応入力",
                "テンプレート、識別子参照、未登録操作、未分類式は検証前に拒否。無断除外0件",
            ),
        ]
    )


def test_equivalence_rejects_overgrant_undergrant_and_unclassified_expression():
    """過剰許可・不足許可を反例付きで返し、識別子を参照する式を有限照合の範囲外として拒否する。"""
    target = 'principal is Caller, action == Action::"invoke", resource is Product'
    permit = f"permit({target});"
    forbid = f"forbid({target});"
    with pytest.raises(EquivalenceMismatch, match="過剰許可") as overgrant:
        invocation_cases(permit)
    assert overgrant.value.counterexample.replay(permit, invocation.SCHEMA) is True
    assert overgrant.value.counterexample.expected is False
    with pytest.raises(EquivalenceMismatch, match="不足許可") as undergrant:
        invocation_cases(permit + "\n" + forbid)
    assert undergrant.value.counterexample.replay(permit + "\n" + forbid, invocation.SCHEMA) is False
    assert undergrant.value.counterexample.expected is True
    with pytest.raises(ValueError, match="対象外"):
        invocation_cases(f'permit({target}) when {{ principal == Caller::"one" }};')
    with pytest.raises(ValueError, match="認可規則がない操作"):
        distributed_rules("", invocation.SCHEMA, "Caller", "Product", {"invoke"}, INVOCATION_ATOMS)


def portal_cases(source):
    actions = set(PORTAL_ACTIONS)
    assert actions == set(policy.PORTAL)
    rules = distributed_rules(source, policy.SCHEMA, "User", "Portal", actions, PORTAL_ATOMS)
    checked = 0
    for row in portal_decisions():
        flags = dict(row.inputs)
        owners = [
            owner for name, owner in (("target_owner", "対象"), ("other_owner", "別組織")) if flags[name]
        ]
        user = {
            "uid": {"type": "User", "id": "利用者"},
            "attrs": {
                "owners": owners,
                "provider": bool(owners),
                "interest": flags["admin"] or flags["scope"],
                **{name: flags[name] for name in ("admin", "leader", "auditor")},
            },
            "parents": [],
        }
        cedar_request = {
            "principal": user["uid"],
            "action": {"type": "Action", "id": flags["action"]},
            "resource": {"type": "Portal", "id": "対象ポータル"},
            "context": {"owner": "対象", "publication": flags["publication"]},
        }
        result = is_authorized(cedar_request, rules, [user], policy.SCHEMA)
        assert not result.diagnostics.errors, (cedar_request, user, result.diagnostics.errors)
        if result.allowed != row.allowed:
            raise EquivalenceMismatch(
                EquivalenceCounterexample(cedar_request, (user,), row.allowed, result.allowed)
            )
        checked += 1
    return checked


def test_distributed_portal_matches_requirement(request):
    """独立Python規則の全状態と実配布ポリシーを照合し、再現用の入力とハッシュを残す。"""
    folder = Path(policy.__file__).parent
    assert {path.stem for path in folder.glob("*.cedar")} == {"portal", "invocation"}
    source = (folder / "portal.cedar").read_bytes()
    checked = portal_cases(source.decode())
    assert checked == 1152
    request.node.user_properties.extend(
        [
            ("要件", "REQ-025"),
            ("配布ポリシーSHA256", sha256(source).hexdigest()),
            ("配布スキーマSHA256", sha256(policy.SCHEMA_TEXT.encode()).hexdigest()),
            ("形式モデルSHA256", sha256(MODEL.with_name("portalaccess.qnt").read_bytes()).hexdigest()),
            (
                "参照規則SHA256",
                sha256(Path(requirement_formalization.__file__).read_bytes()).hexdigest(),
            ),
            ("探索範囲", f"独立Python規則の9操作・7真偽属性、{checked}通り"),
            ("証明結果", "配布物と独立Python規則が全入力で一致"),
            (
                "非対応入力",
                "テンプレート、識別子参照、未登録操作、未分類式は検証前に拒否。無断除外0件",
            ),
        ]
    )


def test_portal_equivalence_detects_changed_rule_and_unmodelled_inputs():
    """許可の追加・拒否の優先・モデルで観測できない属性参照を識別する。"""
    source = Path(policy.__file__).with_name("portal.cedar").read_text()
    scope = 'principal is User, action == Action::"admin", resource is Portal'
    with pytest.raises(EquivalenceMismatch, match="過剰許可") as overgrant:
        portal_cases(source + f"\npermit({scope});")
    over = overgrant.value.counterexample
    assert over.replay(source + f"\npermit({scope});", policy.SCHEMA) is True
    assert over.expected is False and over.entities
    with pytest.raises(EquivalenceMismatch, match="不足許可") as undergrant:
        portal_cases(source + f"\nforbid({scope});")
    under = undergrant.value.counterexample
    assert under.replay(source + f"\nforbid({scope});", policy.SCHEMA) is False
    assert under.expected is True and under.entities
    with pytest.raises(ValueError, match="対象外"):
        portal_cases(source + f'\npermit({scope}) when {{ context.owner == "対象" }};')
