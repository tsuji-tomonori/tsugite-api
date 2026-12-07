"""Python正本から再生用のケースID、操作列、期待値と再現情報を決定する。"""

import json
import re
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Final

from .formal_case_model import CASES, CaseState

ROOT = Path(__file__).resolve().parents[3]
REQUIRED_SEED: Final = 1


@dataclass(frozen=True)
class GeneratedStep:
    """一操作直後に比較する期待状態。"""

    index: int
    operation: str
    changed: tuple[str, ...]
    expected: CaseState


@dataclass(frozen=True)
class GeneratedCase:
    """中間ファイルを介さず実装ドライバーへ渡す再生計画。"""

    identifier: str
    domain: str
    seed: int
    model_sha: str
    expected_sha: str
    steps: tuple[GeneratedStep, ...]

    @property
    def states(self) -> list[CaseState]:
        return [deepcopy(step.expected) for step in self.steps]


class GeneratedStates(list[CaseState]):
    """pytestへ直接渡す期待状態と、その生成根拠。"""

    def __init__(self, case: GeneratedCase, states: list[CaseState] | None = None) -> None:
        self.case = case
        super().__init__(case.states if states is None else states)


def _digest(value: object) -> str:
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode()).hexdigest()


def _model_sha(domain: str, root: Path) -> str:
    path = root / "tests/formal" / f"{domain}.qnt"
    if not path.is_file():
        raise ValueError(f"{domain}: Quintモデルがありません")
    return sha256(path.read_bytes()).hexdigest()


def generate_cases(
    source: Mapping[str, list[CaseState]] = CASES,
    *,
    seed: int = REQUIRED_SEED,
    root: Path = ROOT,
) -> tuple[GeneratedCase, ...]:
    """固定seedでPython正本を同一の再生計画へ変換する。"""
    if seed != REQUIRED_SEED:
        raise ValueError(f"seedは{REQUIRED_SEED}に固定します")
    if not source:
        raise ValueError("生成ケースが空です")
    result = []
    for identifier, states in sorted(source.items()):
        domain, separator, name = identifier.partition(".")
        sampled = re.search(r"\.seed(\d+)-\d+$", identifier)
        case_seed = int(sampled.group(1)) if sampled else seed
        if not separator or not domain or not name or len(states) < 2:
            raise ValueError(f"{identifier}: 完了した操作列が必要です")
        steps = []
        previous: CaseState = {}
        for index, state in enumerate(states):
            if not isinstance(state, dict) or not state:
                raise ValueError(f"{identifier}: 操作{index}の期待状態が空です")
            expected = deepcopy(state)
            changed = tuple(
                sorted(
                    key
                    for key in set(previous) | set(expected)
                    if previous.get(key) != expected.get(key)
                )
            )
            operation = str(expected.get("operation") or expected.get("outcome") or f"state-{index}")
            steps.append(GeneratedStep(index, operation, changed, expected))
            previous = expected
        result.append(
            GeneratedCase(
                identifier,
                domain,
                case_seed,
                _model_sha(domain, root),
                _digest(states),
                tuple(steps),
            )
        )
    identifiers = [case.identifier for case in result]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("生成ケースIDが重複しています")
    return tuple(result)


def replay_states(
    source: Mapping[str, list[CaseState]] = CASES,
    *,
    seed: int = REQUIRED_SEED,
) -> tuple[GeneratedStates, ...]:
    """生成計画を中間JSON/YAMLなしでpytestへ直接渡す。"""
    return tuple(GeneratedStates(case) for case in generate_cases(source, seed=seed))
