"""全要件の検証区分と、独立した有限決定表を保持する。"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from itertools import product

from .formal_case_model import CASES, CaseState
from .policies import Policy
from .requirement_model import REQUIREMENTS, RequirementSource


class VerificationKind(StrEnum):
    """受入条件を検証する責務を区分する。"""

    FINITE_MODEL = "有限状態モデル"
    EXECUTABLE_CONTRACT = "実装適合性"


class ViolationKind(StrEnum):
    """要件品質の違反を区別する。"""

    UNREACHABLE = "到達不能"
    CONTRADICTION = "矛盾"
    MISSING_BOUNDARY = "未分類境界"
    VACUITY = "空虚"
    INTERFERENCE = "環境間干渉"
    REFERENCE_MISMATCH = "参照規則不一致"


class QualityViolation(ValueError):
    """具体的な反例を持つ要件品質違反。"""

    def __init__(
        self,
        kind: ViolationKind,
        message: str,
        counterexample: tuple[tuple[str, object], ...] = (),
    ) -> None:
        super().__init__(message)
        self.kind = kind
        self.counterexample = counterexample


@dataclass(frozen=True)
class Formalization:
    """一つの受入条件に対する検証範囲を表す。"""

    requirement: str
    condition: str
    kind: VerificationKind
    targets: tuple[str, ...]
    implementation_targets: tuple[str, ...]
    reason: str

    @property
    def identifier(self) -> str:
        return f"{self.requirement}/{self.condition}"


def _formalization(requirement: RequirementSource, condition: Policy) -> Formalization:
    quint = tuple(
        target
        for observation in condition.observations
        if observation.method == "Quint"
        for target in observation.targets
    )
    implementation = tuple(
        target
        for observation in condition.observations
        if observation.method == "実装検証"
        for target in observation.targets
    )
    if quint:
        return Formalization(
            requirement.identifier,
            condition.key,
            VerificationKind.FINITE_MODEL,
            quint,
            implementation,
            "到達可能な状態と不変条件を有限モデルで検査し、指定済みの実装観測へ再生する。",
        )
    return Formalization(
        requirement.identifier,
        condition.key,
        VerificationKind.EXECUTABLE_CONTRACT,
        implementation,
        implementation,
        "外部サービス、配備資源、画面または実データの観測を必要とするため、実装契約で検査する。",
    )


def formalizations(
    requirements: Iterable[RequirementSource] = REQUIREMENTS,
) -> tuple[Formalization, ...]:
    """全受入条件を未分類なく検証区分へ変換する。"""
    result = tuple(
        _formalization(requirement, condition)
        for requirement in requirements
        for condition in requirement.conditions
    )
    identifiers = [item.identifier for item in result]
    if not result or len(identifiers) != len(set(identifiers)):
        raise ValueError("受入条件の検証区分が空または重複しています")
    if any(not item.targets or not item.reason.strip() for item in result):
        raise ValueError("受入条件に検証区分、対象、理由が必要です")
    return result


@dataclass(frozen=True)
class Decision:
    """独立した参照規則から生成した一つの決定を表す。"""

    inputs: tuple[tuple[str, object], ...]
    allowed: bool

    def value(self, name: str) -> object:
        return dict(self.inputs)[name]


@dataclass(frozen=True)
class QualityFinding:
    """注入した違反から得た決定的な反例。"""

    identifier: str
    requirement: str
    domain: str
    violation: ViolationKind
    scope: str
    counterexample: tuple[tuple[str, object], ...]
    decision_required: bool = False


@dataclass(frozen=True)
class DomainQualityScope:
    """一つの形式領域に接続した受入条件・ケース・状態数。"""

    domain: str
    conditions: tuple[str, ...]
    cases: tuple[str, ...]
    states: int


@dataclass(frozen=True)
class QualityScope:
    """全受入条件と形式領域の機械的な対象集合。"""

    acceptance_conditions: int
    finite_conditions: int
    executable_conditions: int
    formal_references: int
    formal_cases: int
    formal_domains: int
    formal_states: int
    domains: tuple[DomainQualityScope, ...]


@dataclass(frozen=True)
class ApprovalState:
    """REQ-106の条件分岐と並列承認の進捗を表す。"""

    required: bool
    first: bool = False
    second: bool = False
    finished: bool = False


def approval_allowed(
    state: ApprovalState,
    node: int,
    *,
    self_decision: bool,
    foreign_completed: bool = False,
) -> bool:
    """本人・重複・早すぎる合流を拒否する独立した承認規則。"""
    _ = foreign_completed
    if state.finished or self_decision:
        return False
    if node == 0:
        return not state.first
    if node == 1:
        return state.required and not state.second
    if node == 2:
        return state.first and (state.second or not state.required)
    return False


def approval_transition(
    state: ApprovalState,
    node: int,
    *,
    self_decision: bool,
    foreign_completed: bool = False,
) -> ApprovalState:
    """拒否時は状態を保ち、許可した一段階だけを完了する。"""
    if not approval_allowed(
        state,
        node,
        self_decision=self_decision,
        foreign_completed=foreign_completed,
    ):
        return state
    return ApprovalState(
        required=state.required,
        first=state.first or node == 0,
        second=state.second or node == 1,
        finished=state.finished or node == 2,
    )


def reachable_approval_states(required: bool) -> frozenset[ApprovalState]:
    """正常な担当者の操作で到達できる承認状態を列挙する。"""
    pending = [ApprovalState(required)]
    reached = set(pending)
    while pending:
        state = pending.pop()
        for node in range(3):
            following = approval_transition(state, node, self_decision=False)
            if following not in reached:
                reached.add(following)
                pending.append(following)
    return frozenset(reached)


def approval_decisions(
    rule: Callable[..., bool] = approval_allowed,
) -> tuple[Decision, ...]:
    """到達可能な承認状態と環境分離を含む決定表を生成する。"""
    decisions = []
    for required in (False, True):
        for state, environment, foreign_completed, node, self_decision in product(
            sorted(
                reachable_approval_states(required),
                key=lambda item: (item.first, item.second, item.finished),
            ),
            ("sandbox", "production"),
            (False, True),
            range(3),
            (False, True),
        ):
            inputs = (
                ("environment", environment),
                ("foreign_completed", foreign_completed),
                ("required", state.required),
                ("first", state.first),
                ("second", state.second),
                ("finished", state.finished),
                ("node", node),
                ("applicant", self_decision),
            )
            decisions.append(
                Decision(
                    inputs,
                    rule(
                        state,
                        node,
                        self_decision=self_decision,
                        foreign_completed=foreign_completed,
                    ),
                )
            )
    return tuple(decisions)


def invocation_allowed(
    *,
    approved: bool,
    member: bool,
    personal: bool,
    audience: bool,
    stopped: bool,
    foreign_approved: bool = False,
) -> bool:
    """REQ-027の利用資格、公開範囲、停止状態から商品呼出可否を決める。"""
    _ = foreign_approved
    return approved and audience and (member or personal) and not stopped


def invocation_decisions(
    rule: Callable[..., bool] = invocation_allowed,
) -> tuple[Decision, ...]:
    """環境と他環境の状態を含む商品呼出の決定表を生成する。"""
    names = ("approved", "member", "personal", "audience", "stopped")
    decisions = []
    for environment, foreign_approved, values in product(
        ("sandbox", "production"), (False, True), product((False, True), repeat=len(names))
    ):
        local = dict(zip(names, values, strict=True))
        inputs = (
            ("environment", environment),
            ("foreign_approved", foreign_approved),
            *((name, local[name]) for name in names),
        )
        decisions.append(Decision(inputs, rule(**local, foreign_approved=foreign_approved)))
    return tuple(decisions)


PORTAL_ACTIONS = (
    "admin",
    "asset_owner",
    "audit",
    "interest",
    "manage_grants",
    "member",
    "provider",
    "register",
    "review_trial",
)


def portal_allowed(
    action: str,
    *,
    admin: bool,
    auditor: bool,
    leader: bool,
    target_owner: bool,
    other_owner: bool,
    scope: bool,
    publication: bool,
) -> bool:
    """REQ-025の操作と業務属性だけからポータル利用可否を決める。"""
    if action == "member":
        return True
    if action == "admin":
        return admin
    if action in {"asset_owner", "register"}:
        return target_owner
    if action == "provider":
        return target_owner or other_owner
    if action == "manage_grants":
        return target_owner or other_owner or leader
    if action == "audit":
        return admin or auditor or leader
    if action == "interest":
        return admin or scope
    if action == "review_trial":
        return admin if publication else target_owner
    raise ValueError(f"未定義のポータル操作です: {action}")


def portal_decisions(
    rule: Callable[..., bool] = portal_allowed,
) -> tuple[Decision, ...]:
    """全ポータル操作と観測可能な業務属性の決定表を生成する。"""
    names = (
        "admin",
        "auditor",
        "leader",
        "target_owner",
        "other_owner",
        "scope",
        "publication",
    )
    decisions = []
    for action, values in product(PORTAL_ACTIONS, product((False, True), repeat=len(names))):
        flags = dict(zip(names, values, strict=True))
        decisions.append(
            Decision(
                (("action", action), *((name, flags[name]) for name in names)),
                rule(action, **flags),
            )
        )
    return tuple(decisions)


def validate_decisions(
    decisions: Iterable[Decision],
    *,
    boundaries: Mapping[str, frozenset[object]],
    isolation: frozenset[str],
) -> None:
    """矛盾、未分類境界、空虚な決定、環境間干渉を拒否する。"""
    rows = tuple(decisions)
    if not rows:
        raise QualityViolation(ViolationKind.UNREACHABLE, "到達可能な正常系がありません")
    outcomes: dict[tuple[tuple[str, object], ...], bool] = {}
    for row in rows:
        if row.inputs in outcomes and outcomes[row.inputs] != row.allowed:
            raise QualityViolation(
                ViolationKind.CONTRADICTION,
                f"同じ入力に矛盾した決定があります: {row.inputs}",
                row.inputs,
            )
        outcomes[row.inputs] = row.allowed
    for name, expected in boundaries.items():
        actual = {row.value(name) for row in rows}
        if actual != expected:
            missing = tuple(sorted(expected - actual, key=repr))
            raise QualityViolation(
                ViolationKind.MISSING_BOUNDARY,
                f"{name} の境界が未分類です: {missing}",
                ((name, missing),),
            )
    if {row.allowed for row in rows} != {False, True}:
        raise QualityViolation(
            ViolationKind.VACUITY,
            "許可または禁止が空虚です",
            (("allowed", tuple(sorted({row.allowed for row in rows}))),),
        )

    groups: dict[tuple[tuple[str, object], ...], set[bool]] = defaultdict(set)
    for row in rows:
        key = tuple(item for item in row.inputs if item[0] not in isolation)
        groups[key].add(row.allowed)
    if conflicting := [key for key, values in groups.items() if len(values) != 1]:
        raise QualityViolation(
            ViolationKind.INTERFERENCE,
            f"他環境の状態が決定へ干渉しています: {conflicting[0]}",
            conflicting[0],
        )


def validate_reference(
    expected: Iterable[Decision],
    actual: Iterable[Decision],
) -> None:
    """独立参照規則と候補規則の最初の不一致を反例として返す。"""
    expected_rows = {row.inputs: row.allowed for row in expected}
    actual_rows = {row.inputs: row.allowed for row in actual}
    if expected_rows.keys() != actual_rows.keys():
        missing = tuple(sorted(expected_rows.keys() - actual_rows.keys(), key=repr))
        counterexample = missing[0] if missing else ()
        raise QualityViolation(
            ViolationKind.MISSING_BOUNDARY,
            "参照規則の入力境界が候補規則にありません",
            counterexample,
        )
    for inputs, allowed in expected_rows.items():
        if actual_rows[inputs] != allowed:
            raise QualityViolation(
                ViolationKind.REFERENCE_MISMATCH,
                f"参照規則と異なる決定です: {inputs}",
                inputs,
            )


def _invocation_without_stop(**inputs: bool) -> bool:
    return inputs["approved"] and inputs["audience"] and (inputs["member"] or inputs["personal"])


def _approval_accepts_self(
    state: ApprovalState,
    node: int,
    *,
    self_decision: bool,
    foreign_completed: bool = False,
) -> bool:
    _ = self_decision, foreign_completed
    if state.finished:
        return False
    if node == 0:
        return not state.first
    if node == 1:
        return state.required and not state.second
    if node == 2:
        return state.first and (state.second or not state.required)
    return False


def _portal_lets_owner_review_publication(action: str, **inputs: bool) -> bool:
    if action == "review_trial":
        return inputs["target_owner"]
    return portal_allowed(action, **inputs)


def _finding(
    identifier: str,
    requirement: str,
    domain: str,
    scope: str,
    expected: ViolationKind,
    check: Callable[[], None],
) -> QualityFinding:
    try:
        check()
    except QualityViolation as violation:
        if violation.kind != expected:
            raise AssertionError(
                f"{identifier} は {expected.value} ではなく {violation.kind.value} を検出しました"
            ) from violation
        return QualityFinding(
            identifier,
            requirement,
            domain,
            violation.kind,
            scope,
            violation.counterexample,
        )
    raise AssertionError(f"{identifier} の違反を検出できませんでした")


def quality_counterexamples() -> tuple[QualityFinding, ...]:
    """利用権・承認・ポータル認可の品質違反と最小反例を生成する。"""
    invocation = invocation_decisions()
    first = invocation[0]
    foreign = next(row for row in invocation if row.value("foreign_approved") is True)
    return (
        _finding(
            "invocation.contradiction",
            "REQ-027/AC-01",
            "利用権",
            "同じ入力に許可と拒否を定義した場合",
            ViolationKind.CONTRADICTION,
            lambda: validate_decisions(
                (*invocation, replace(first, allowed=not first.allowed)),
                boundaries=INVOCATION_BOUNDARIES,
                isolation=frozenset({"foreign_approved"}),
            ),
        ),
        _finding(
            "invocation.missing-environment",
            "REQ-027/AC-01",
            "利用権",
            "productionの入力を分類しなかった場合",
            ViolationKind.MISSING_BOUNDARY,
            lambda: validate_decisions(
                tuple(row for row in invocation if row.value("environment") == "sandbox"),
                boundaries=INVOCATION_BOUNDARIES,
                isolation=frozenset({"foreign_approved"}),
            ),
        ),
        _finding(
            "invocation.vacuous-deny",
            "REQ-027/AC-01",
            "利用権",
            "全入力を拒否して許可規則を空虚にした場合",
            ViolationKind.VACUITY,
            lambda: validate_decisions(
                tuple(replace(row, allowed=False) for row in invocation),
                boundaries=INVOCATION_BOUNDARIES,
                isolation=frozenset({"foreign_approved"}),
            ),
        ),
        _finding(
            "invocation.environment-interference",
            "REQ-027/AC-01",
            "利用権",
            "他環境の承認状態で決定を変えた場合",
            ViolationKind.INTERFERENCE,
            lambda: validate_decisions(
                tuple(
                    replace(row, allowed=not row.allowed) if row == foreign else row
                    for row in invocation
                ),
                boundaries=INVOCATION_BOUNDARIES,
                isolation=frozenset({"foreign_approved"}),
            ),
        ),
        _finding(
            "invocation.ignores-stop",
            "REQ-027/AC-01",
            "利用権",
            "停止状態を参照しない候補規則",
            ViolationKind.REFERENCE_MISMATCH,
            lambda: validate_reference(invocation, invocation_decisions(_invocation_without_stop)),
        ),
        _finding(
            "approval.accepts-self",
            "REQ-106/AC-01",
            "承認",
            "申請者本人を拒否しない候補規則",
            ViolationKind.REFERENCE_MISMATCH,
            lambda: validate_reference(approval_decisions(), approval_decisions(_approval_accepts_self)),
        ),
        _finding(
            "portal.owner-reviews-publication",
            "REQ-025/AC-03",
            "ポータル認可",
            "公開審査を商品所有者にも許可する候補規則",
            ViolationKind.REFERENCE_MISMATCH,
            lambda: validate_reference(
                portal_decisions(),
                portal_decisions(_portal_lets_owner_review_publication),
            ),
        ),
    )


def quality_scope(
    items: Iterable[Formalization] | None = None,
    cases: Mapping[str, list[CaseState]] | None = None,
) -> QualityScope:
    """全受入条件と名前付き形式ケースの双方向の対象集合を検査する。"""
    rows = tuple(items if items is not None else formalizations())
    model = CASES if cases is None else cases
    identifiers = {item.identifier for item in rows}
    if not rows or len(identifiers) != len(rows):
        raise ValueError("受入条件の品質対象が空または重複しています")
    finite = tuple(item for item in rows if item.kind == VerificationKind.FINITE_MODEL)
    executable = tuple(item for item in rows if item.kind == VerificationKind.EXECUTABLE_CONTRACT)
    if len(finite) + len(executable) != len(rows):
        raise ValueError("未分類の受入条件があります")
    if any(not item.targets for item in executable):
        raise ValueError("実装適合性の検証先がない受入条件があります")

    owners: dict[str, set[str]] = defaultdict(set)
    for item in finite:
        for target in item.targets:
            owners[target].add(item.identifier)
    targets = set(owners)
    names = set(model)
    if missing := targets - names:
        raise ValueError(f"名前付き形式ケースがありません: {sorted(missing)}")
    if orphan := names - targets:
        raise ValueError(f"受入条件に未接続の形式ケースがあります: {sorted(orphan)}")
    if short := sorted(name for name, states in model.items() if len(states) < 2):
        raise ValueError(f"初期状態と操作後状態が揃わない形式ケースがあります: {short}")

    domains = []
    for domain in sorted({name.split(".", 1)[0] for name in names}):
        domain_cases = tuple(sorted(name for name in names if name.startswith(domain + ".")))
        conditions = tuple(sorted({owner for name in domain_cases for owner in owners[name]}))
        if not conditions:
            raise ValueError(f"受入条件に未接続の形式領域があります: {domain}")
        domains.append(
            DomainQualityScope(
                domain,
                conditions,
                domain_cases,
                sum(len(model[name]) for name in domain_cases),
            )
        )
    return QualityScope(
        acceptance_conditions=len(rows),
        finite_conditions=len(finite),
        executable_conditions=len(executable),
        formal_references=sum(len(item.targets) for item in finite),
        formal_cases=len(model),
        formal_domains=len(domains),
        formal_states=sum(len(states) for states in model.values()),
        domains=tuple(domains),
    )


INVOCATION_BOUNDARIES: Mapping[str, frozenset[object]] = {
    "environment": frozenset({"sandbox", "production"}),
    "foreign_approved": frozenset({False, True}),
    "approved": frozenset({False, True}),
    "member": frozenset({False, True}),
    "personal": frozenset({False, True}),
    "audience": frozenset({False, True}),
    "stopped": frozenset({False, True}),
}


def render_report(items: Iterable[Formalization]) -> str:
    """検証区分をコードから閲覧用Markdownへ変換する。"""
    rows = tuple(items)
    counts = {kind: sum(item.kind == kind for item in rows) for kind in VerificationKind}
    lines = [
        "<!-- Generated by packages/tools/design/requirement_formalization.py. -->",
        "",
        "# 要件の形式化・実装適合性検証区分",
        "",
        f"全{len(rows)}受入条件。有限状態モデル{counts[VerificationKind.FINITE_MODEL]}件、"
        f"実装適合性{counts[VerificationKind.EXECUTABLE_CONTRACT]}件。",
        "",
        "| 受入条件 | 区分 | 検証対象 | 理由 |",
        "| --- | --- | --- | --- |",
    ]
    for item in rows:
        targets = "<br>".join(f"`{target}`" for target in item.targets)
        lines.append(f"| {item.identifier} | {item.kind.value} | {targets} | {item.reason} |")
    return "\n".join(lines) + "\n"


def render_quality_report(findings: Iterable[QualityFinding], scope: QualityScope | None = None) -> str:
    """反例・適用範囲・判断待ちを閲覧用Markdownへ変換する。"""
    rows = tuple(findings)
    coverage = scope or quality_scope()
    waiting = sum(item.decision_required for item in rows)
    lines = [
        "<!-- Generated by packages/tools/design/requirement_formalization.py. -->",
        "",
        "# 要件品質の反例",
        "",
        f"確定違反 {len(rows) - waiting}件、要件判断待ち {waiting}件。",
        "未知の業務目的が完全であることは保証しない。ここでは列挙した入力境界だけを検査する。",
        "",
        "| ID | 要件 | 領域 | 違反 | 適用範囲 | 反例 | 判断待ち |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in rows:
        counterexample = "<br>".join(f"`{name}={value!r}`" for name, value in item.counterexample)
        lines.append(
            f"| {item.identifier} | {item.requirement} | {item.domain} | "
            f"{item.violation.value} | {item.scope} | {counterexample or '入力なし'} | "
            f"{'はい' if item.decision_required else 'いいえ'} |"
        )
    lines.extend(
        [
            "",
            "## 全対象の検証範囲",
            "",
            f"受入条件 {coverage.acceptance_conditions}件（有限状態モデル "
            f"{coverage.finite_conditions}件、実装適合性 {coverage.executable_conditions}件）。",
            f"形式参照 {coverage.formal_references}件、名前付きケース "
            f"{coverage.formal_cases}件、{coverage.formal_domains}領域、"
            f"{coverage.formal_states}状態。",
            "",
            "| 形式領域 | 受入条件 | ケース | 状態 |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    lines.extend(
        f"| {domain.domain} | {len(domain.conditions)} | {len(domain.cases)} | {domain.states} |"
        for domain in coverage.domains
    )
    return "\n".join(lines) + "\n"
