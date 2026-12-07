"""業務目的から受入条件と観測結果までの追跡をPython正本から組み立てる。"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256

from .policies import Observation, Policy
from .requirement_model import REQUIREMENTS, RequirementSource


class TraceVerdict(StrEnum):
    """業務目的または受入条件の確認状態。"""

    CONFIRMED = "確認済み"
    WAITING = "判断待ち"
    NOT_APPLICABLE = "適用外"
    INCOMPLETE = "未確認"
    FAILED = "不合格"


@dataclass(frozen=True)
class ObservationTrace:
    """一つの検証方法と実行結果の対応。"""

    observation: Observation
    nodes: tuple[tuple[str, tuple[str, ...]], ...]
    verdict: TraceVerdict
    reason: str


@dataclass(frozen=True)
class ConditionTrace:
    """受入条件の検証対象と観測結果。"""

    condition: Policy
    observations: tuple[ObservationTrace, ...]
    verdict: TraceVerdict


@dataclass(frozen=True)
class PurposeTrace:
    """一要件の関係者・目的・受入条件・観測結果。"""

    requirement: RequirementSource
    stakeholder: str
    outcome: str
    conditions: tuple[ConditionTrace, ...]
    verdict: TraceVerdict


@dataclass(frozen=True)
class PurposeScope:
    """全要件の業務目的レビュー対象。"""

    requirements: int
    conditions: int
    confirmed: int
    waiting: int
    not_applicable: int
    operational_waiting: int
    traces: tuple[PurposeTrace, ...]


def stakeholder(requirement: RequirementSource) -> str:
    """要件名から業務を行う関係者を取得する。"""
    match = re.match(r"\*\*([^*]+)\*\*は、", requirement.title)
    if match:
        return match.group(1)
    if requirement.title.startswith("品質目標　"):
        return "運用担当者"
    raise ValueError(f"{requirement.identifier}: 関係者を特定できません")


def outcome(requirement: RequirementSource) -> str:
    """要件名から関係者が達成したい結果を取得する。"""
    text = requirement.title.replace("**", "")
    if text.startswith("品質目標　"):
        return text.removeprefix("品質目標　")
    _, marker, result = text.partition("は、")
    if not marker or not result.strip():
        raise ValueError(f"{requirement.identifier}: 達成したい結果を特定できません")
    return result.strip()


def _result_targets(
    results: Mapping[str, set[str]],
) -> dict[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]]:
    targets: dict[tuple[str, str], list[tuple[str, tuple[str, ...]]]] = defaultdict(list)
    for node, raw_statuses in results.items():
        function, _, case = node.partition("::")[2].partition("[")
        statuses = tuple(sorted(raw_statuses))
        targets["実装検証", function].append((node, statuses))
        if case.endswith("]"):
            targets["Quint", case[:-1]].append((node, statuses))
    return {key: tuple(sorted(nodes)) for key, nodes in targets.items()}


def _observation_trace(
    observation: Observation,
    targets: Mapping[tuple[str, str], tuple[tuple[str, tuple[str, ...]], ...]],
) -> ObservationTrace:
    groups = tuple(targets.get((observation.method, target), ()) for target in observation.targets)
    nodes = tuple(node for group in groups for node in group)
    missing = any(not group for group in groups)
    ambiguous = observation.method == "実装検証" and any(
        group and len({node.split("[", 1)[0] for node, _ in group}) != 1 for group in groups
    )
    if missing or ambiguous:
        return ObservationTrace(
            observation,
            nodes,
            TraceVerdict.INCOMPLETE,
            "指定した検証先の実行結果を一意に特定できない",
        )
    if observation.expected.startswith("運用実測："):
        return ObservationTrace(
            observation,
            nodes,
            TraceVerdict.WAITING,
            "境界値検査は完了しても、対象期間の実測と外部根拠が揃うまで達成としない",
        )
    statuses = {status for _, values in nodes for status in values}
    if statuses & {"失敗", "エラー"}:
        return ObservationTrace(observation, nodes, TraceVerdict.FAILED, "検証先が失敗した")
    if statuses == {"対象外"}:
        return ObservationTrace(
            observation,
            nodes,
            TraceVerdict.NOT_APPLICABLE,
            "今回の差分CIでは検証層が実行計画の対象外",
        )
    if not statuses or statuses - {"成功"}:
        return ObservationTrace(
            observation,
            nodes,
            TraceVerdict.INCOMPLETE,
            "未実行・スキップ・証跡不足または一部だけの成功がある",
        )
    return ObservationTrace(observation, nodes, TraceVerdict.CONFIRMED, "指定した観測結果が成功した")


def _aggregate(verdicts: Iterable[TraceVerdict]) -> TraceVerdict:
    values = tuple(verdicts)
    for verdict in (
        TraceVerdict.FAILED,
        TraceVerdict.INCOMPLETE,
        TraceVerdict.WAITING,
        TraceVerdict.NOT_APPLICABLE,
    ):
        if verdict in values:
            return verdict
    return TraceVerdict.CONFIRMED


def trace_requirement(
    requirement: RequirementSource,
    results: Mapping[str, set[str]],
) -> PurposeTrace:
    """一要件の業務目的と指定済みの観測結果だけを結び付ける。"""
    targets = _result_targets(results)
    conditions = tuple(
        ConditionTrace(
            condition,
            tuple(_observation_trace(observation, targets) for observation in condition.observations),
            TraceVerdict.CONFIRMED,
        )
        for condition in requirement.conditions
    )
    conditions = tuple(
        ConditionTrace(row.condition, row.observations, _aggregate(o.verdict for o in row.observations))
        for row in conditions
    )
    return PurposeTrace(
        requirement,
        stakeholder(requirement),
        outcome(requirement),
        conditions,
        _aggregate(row.verdict for row in conditions),
    )


def purpose_scope(
    requirements: Iterable[RequirementSource] = REQUIREMENTS,
) -> PurposeScope:
    """全要件に関係者・目的・成功条件・検証先があることを確認する。"""
    items = tuple(requirements)
    identifiers = [item.identifier for item in items]
    if not items or len(identifiers) != len(set(identifiers)):
        raise ValueError("業務目的の対象要件が空または重複しています")
    traces = []
    operational_waiting = 0
    for item in items:
        if not item.background.strip() or not item.purpose.strip() or not item.conditions:
            raise ValueError(f"{item.identifier}: 背景・業務目的・受入条件が必要です")
        if any(not condition.observations for condition in item.conditions):
            raise ValueError(f"{item.identifier}: 観測可能な成功条件が必要です")
        operational_waiting += sum(
            observation.expected.startswith("運用実測：")
            for condition in item.conditions
            for observation in condition.observations
        )
        traces.append(trace_requirement(item, {}))
    return PurposeScope(
        requirements=len(items),
        conditions=sum(len(item.conditions) for item in items),
        confirmed=len(items),
        waiting=0,
        not_applicable=0,
        operational_waiting=operational_waiting,
        traces=tuple(traces),
    )


def _anchor(node: str) -> str:
    return "test-" + sha256(node.encode()).hexdigest()[:16]


def render_trace(trace: PurposeTrace) -> tuple[list[str], list[str]]:
    """業務目的から観測結果までと逆方向の対応を閲覧用にする。"""
    lines = [
        f"関係者　{trace.stakeholder}",
        "",
        f"達成したいこと　{trace.outcome}",
        "",
        f"業務目的　{trace.requirement.purpose}",
        "",
        "根拠　Python要件正本の背景・採否・変更履歴",
        "",
        f"追跡判定　{trace.verdict.value}",
        "",
    ]
    missing = []
    conditions_by_node: dict[str, set[str]] = defaultdict(set)
    for condition in trace.conditions:
        lines.extend(
            [
                f"### {condition.condition.key}　{condition.verdict.value}",
                "",
                condition.condition.text,
                "",
            ]
        )
        for observation in condition.observations:
            lines.append(
                f"- {observation.observation.method}　{observation.observation.expected}　"
                f"**{observation.verdict.value}**"
            )
            if observation.verdict == TraceVerdict.INCOMPLETE and not observation.nodes:
                for target in observation.observation.targets:
                    message = (
                        f"{trace.requirement.identifier} {condition.condition.key} "
                        f"の検証先を特定できません　{target}"
                    )
                    missing.append(message)
                    lines.append(f"  - {message}")
            for node, statuses in observation.nodes:
                conditions_by_node[node].add(condition.condition.key)
                lines.append(
                    f"  - [`{node}`](#{_anchor(node)})　"
                    f"{'・'.join(statuses) or observation.verdict.value}"
                )
            if observation.reason:
                lines.append(f"  - 判定理由　{observation.reason}")
        lines.append("")
    lines.extend(["### テストから受入条件を引く", ""])
    for node in sorted(conditions_by_node):
        links = "、".join(f"[{key}](#{key.lower()})" for key in sorted(conditions_by_node[node]))
        lines.append(f"- [`{node}`](#{_anchor(node)})　{links}")
    return lines, missing


def render_scope(scope: PurposeScope) -> str:
    """全要件の業務目的レビュー範囲を生成する。"""
    counts = Counter(
        {
            TraceVerdict.CONFIRMED.value: scope.confirmed,
            TraceVerdict.WAITING.value: scope.waiting,
            TraceVerdict.NOT_APPLICABLE.value: scope.not_applicable,
        }
    )
    lines = [
        "<!-- Generated by packages/tools/design/business_traceability.py. -->",
        "# 業務目的と受入条件の追跡範囲",
        "",
        f"対象 {scope.requirements}要件・{scope.conditions}受入条件。",
        f"業務目的レビューは確認済み {counts['確認済み']}件、判断待ち {counts['判断待ち']}件、"
        f"適用外 {counts['適用外']}件。",
        f"運用実績の判断待ち {scope.operational_waiting}条件。境界値テストの成功だけでは達成に数えない。",
        "",
        "| 要件 | 関係者 | 達成したいこと | 業務目的 | 受入条件 |",
        "| --- | --- | --- | --- | ---: |",
    ]
    lines.extend(
        "| "
        + " | ".join(
            (
                trace.requirement.identifier,
                trace.stakeholder,
                trace.outcome.replace("|", "\\|"),
                trace.requirement.purpose.replace("|", "\\|").replace("\n", "<br>"),
                str(len(trace.conditions)),
            )
        )
        + " |"
        for trace in scope.traces
    )
    return "\n".join(lines) + "\n"
