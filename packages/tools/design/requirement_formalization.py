"""全要件の検証区分と、独立した有限決定表を保持する。"""

from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from itertools import product

from .policies import Policy
from .requirement_model import REQUIREMENTS, RequirementSource


class VerificationKind(StrEnum):
    """受入条件を検証する責務を区分する。"""

    FINITE_MODEL = "有限状態モデル"
    EXECUTABLE_CONTRACT = "実装適合性"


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


def validate_decisions(
    decisions: Iterable[Decision],
    *,
    boundaries: Mapping[str, frozenset[object]],
    isolation: frozenset[str],
) -> None:
    """矛盾、未分類境界、空虚な決定、環境間干渉を拒否する。"""
    rows = tuple(decisions)
    if not rows:
        raise ValueError("到達可能な正常系がありません")
    outcomes: dict[tuple[tuple[str, object], ...], bool] = {}
    for row in rows:
        if row.inputs in outcomes and outcomes[row.inputs] != row.allowed:
            raise ValueError(f"同じ入力に矛盾した決定があります: {row.inputs}")
        outcomes[row.inputs] = row.allowed
    for name, expected in boundaries.items():
        actual = {row.value(name) for row in rows}
        if actual != expected:
            raise ValueError(f"{name} の境界が未分類です: {expected - actual}")
    if {row.allowed for row in rows} != {False, True}:
        raise ValueError("許可または禁止が空虚です")

    groups: dict[tuple[tuple[str, object], ...], set[bool]] = defaultdict(set)
    for row in rows:
        key = tuple(item for item in row.inputs if item[0] not in isolation)
        groups[key].add(row.allowed)
    if conflicting := [key for key, values in groups.items() if len(values) != 1]:
        raise ValueError(f"他環境の状態が決定へ干渉しています: {conflicting[0]}")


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
