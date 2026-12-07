"""形式操作列の各状態差分が実装再生で観測される契約を確認する。"""

import pytest

from tests.support.quint import observations


def test_formal_trace_requires_each_changed_step_to_be_observed():
    """操作列の途中打切りと無関係な項目だけの読取りを拒否し、全状態差分の観測を受理する。"""
    states = [
        {"operation": "idle", "approved": False, "environment": "sandbox"},
        {"operation": "request", "approved": False, "environment": "sandbox"},
        {"operation": "approve", "approved": True, "environment": "sandbox"},
    ]
    complete = observations("review.approveTest", states)
    assert complete[1]["operation"] == "request"
    assert complete[2]["approved"] is True
    assert complete.verify() == (
        "review.approveTest 操作1　operation",
        "review.approveTest 操作2　approved",
    )

    truncated = observations("review.approveTest", states)
    assert truncated[1]["operation"] == "request"
    with pytest.raises(AssertionError, match="操作 2"):
        truncated.verify()

    unrelated = observations("review.approveTest", states)
    assert unrelated[1]["environment"] == "sandbox"
    assert unrelated[2]["environment"] == "sandbox"
    with pytest.raises(AssertionError, match="操作 1"):
        unrelated.verify()
