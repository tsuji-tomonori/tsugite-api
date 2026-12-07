"""Python正本から生成した操作列を中間ファイルなしで実装へ渡す。"""

import ast
from copy import deepcopy
from pathlib import Path

import pytest

from packages.tools.design.formal_case_generation import (
    REQUIRED_SEED,
    GeneratedStates,
    generate_cases,
    replay_states,
)
from packages.tools.design.formal_case_model import CASES
from packages.tools.testing.requirement_evidence import replay_functions

ROOT = Path(__file__).resolve().parents[3]


def test_python_case_generation_is_deterministic_and_direct():
    """全ケースのID・操作列・期待値・seed・モデルSHAをPythonから同じ順序で生成する。"""
    first = generate_cases()
    assert first == generate_cases()
    assert [case.identifier for case in first] == sorted(CASES)
    assert all(case.seed == REQUIRED_SEED for case in first)
    assert all(len(case.model_sha) == len(case.expected_sha) == 64 for case in first)
    assert all(case.states == CASES[case.identifier] for case in first)
    assert {case.domain for case in first} == set(replay_functions(ROOT))


def test_generation_rejects_empty_truncated_seed_and_missing_driver(tmp_path):
    """空生成・一状態への打切り・seedずれ・再生先のない領域を合格にしない。"""
    with pytest.raises(ValueError, match="空"):
        generate_cases({})
    with pytest.raises(ValueError, match="操作列"):
        generate_cases({"approvalflow.cutTest": [{"operation": "init"}]})
    with pytest.raises(ValueError, match="seed"):
        generate_cases(seed=REQUIRED_SEED + 1)
    with pytest.raises(ValueError, match="Quintモデル"):
        generate_cases({"missing.caseTest": [{"value": 0}, {"value": 1}]}, root=tmp_path)


def test_requirement_change_updates_expected_trace():
    """独立正本の期待状態を変えると実装由来の分岐を使わず再生SHAと期待値が変わる。"""
    original = generate_cases()
    source = deepcopy(CASES)
    identifier = original[0].identifier
    key = next(iter(source[identifier][-1]))
    source[identifier][-1][key] = "changed-expectation"
    changed = {case.identifier: case for case in generate_cases(source)}[identifier]
    assert changed.expected_sha != original[0].expected_sha
    assert changed.steps[-1].expected[key] == "changed-expectation"


def test_replay_states_keep_generation_metadata():
    """実装ドライバーへ渡す状態列にケースID・seed・モデルSHA・期待値SHAを保持する。"""
    generated = replay_states()
    assert all(isinstance(states, GeneratedStates) for states in generated)
    assert all(states.case.states == list(states) for states in generated)
    assert all(states.case.identifier in CASES for states in generated)


def test_pytest_plugin_delays_generated_case_import_for_rollback():
    """比較元の作業ツリーに新しい生成器がなくてもpytestプラグインを読み込める。"""
    tree = ast.parse((ROOT / "tests/support/pytest_cases.py").read_bytes())
    assert not any(
        isinstance(node, ast.ImportFrom)
        and node.module == "packages.tools.design.formal_case_generation"
        for node in tree.body
    )
