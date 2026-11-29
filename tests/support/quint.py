"""Quintが生成した確定履歴をpytestの入力にする。"""

import json
import os
from pathlib import Path

import pytest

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


def observations(states):
    return [
        {**state, "response": HTTP_STATUS[state["outcome"]]} if "outcome" in state else state
        for state in states
    ]


def histories(domain):
    cases = dict(CASES)
    if source := os.getenv("QUINT_SAMPLES"):
        cases.update(json.loads(Path(source).read_text(encoding="utf-8")))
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
