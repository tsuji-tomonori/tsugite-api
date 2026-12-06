"""Quintが生成した確定履歴をpytestの入力にする。"""

import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from tests.formal.sample import sample

CASES = json.loads((Path(__file__).parents[1] / "formal/cases.json").read_text())


HTTP_STATUS = {
    "idle": 0,
    "allowed": 200,
    "created": 201,
    "invalidIdentity": 400,
    "unauthenticated": 401,
    "forbidden": 403,
    "absent": 404,
    "conflict": 409,
    "invalid": 422,
    "limited": 429,
    "unreachable": 502,
}


def observations(states: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {**state, "response": HTTP_STATUS[state["outcome"]]} if "outcome" in state else state
        for state in states
    ]


def histories(domain: str) -> list[pytest.ParameterSet]:
    cases = dict(CASES)
    if quint := os.getenv("QUINT_SAMPLE_EXECUTABLE"):
        cases.update(sample(quint))
    selected = [
        pytest.param(
            observations(states),
            id=name,
            marks=pytest.mark.case_detail("形式仕様の操作と期待状態を照合する。"),
        )
        for name, states in cases.items()
        if name.split(".")[0] == domain
    ]
    if not selected:
        raise ValueError(f"{domain} の操作列がありません")
    return selected


def decisions(state: dict[str, Any]) -> Iterator[tuple[int, set[str], bool]]:
    """Quintの軸に沿って、許可・拒否の入力を漏れなく展開する。"""
    weights = dict(state["axes"]["#map"])
    assert sorted(weights.values()) == [1 << i for i in range(len(weights))]
    granted = set(state["permitted"]["#set"])
    for mask in range(1 << len(weights)):
        yield mask, {name for name, bit in weights.items() if mask & bit}, mask in granted
