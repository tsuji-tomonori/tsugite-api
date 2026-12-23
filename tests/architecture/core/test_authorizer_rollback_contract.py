"""旧版と現行の呼出し契約を意図して分離していることを確認する。"""

from pathlib import Path

import pytest

from tests.recovery.authorizer_contract import CURRENT, LEGACY, adapt, contract_call, contract_shape

ROOT = Path(__file__).resolve().parents[3]


def test_only_known_legacy_authorizer_expectation_is_adapted():
    """旧版は環境引数を追加する前の期待、現行は環境を拘束する期待を保持する。"""
    current = (ROOT / "packages/api-auth/tests/test_authorizer.py").read_text()
    legacy = "def test_allow_operation():\n    " + LEGACY + "\n"
    modern = "def test_allow_operation():\n    " + CURRENT + "\n"
    adapted = adapt(current, legacy)
    assert contract_shape(contract_call(adapted)) == contract_shape(contract_call(legacy))
    assert adapt(current, modern) == current
    assert contract_shape(contract_call(current)) == contract_shape(contract_call(modern))
    assert (
        adapted.partition("def test_reject_invalid_event_before_database")[2]
        == current.partition("def test_reject_invalid_event_before_database")[2]
    )


def test_unknown_authorizer_contract_is_not_accepted():
    """未知の版や期待の欠落は回復成功とはみなさない。"""
    current = "def test_allow_operation():\n    " + CURRENT + "\n"
    with pytest.raises(ValueError, match="未知"):
        adapt(current, current.replace('environment="sandbox"', 'environment="production"'))
    with pytest.raises(ValueError, match="一意"):
        adapt(current, "def test_allow_operation():\n    pass\n")
    with pytest.raises(ValueError, match="現行"):
        adapt(current.replace('environment="sandbox"', 'environment="production"'), current)
