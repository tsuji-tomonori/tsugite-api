"""受入条件の名簿と双方向追跡の登録状況を照合する。"""

import pytest

from packages.tools.design.obligation_inventory import current_inventory, inventory


def test_inventory_lists_conditions_without_claims_and_rejects_invalid_registrations():
    """未登録の条件を残し、未分類、孤立、重複をそれぞれ拒否する。"""
    roster = ("REQ-001/AC-01", "REQ-001/AC-02")
    first, second = roster
    methods = ((first, "model", ("sample",)), (second, "unit", ("other",)))
    claim = (first, "claim", "sample")
    result = inventory(roster, methods, (claim,), {"sample": ("layer",)})
    assert result["claim_to_condition"] == {"claim": first}
    assert [row["trace_registration"] for row in result["conditions"]] == [
        "registered",
        "unregistered",
    ]
    assert result["conditions"][0]["cross_layer_obligations"] == ["layer"]
    with pytest.raises(ValueError, match="未定義"):
        inventory(roster, methods[:1], (), {})
    with pytest.raises(ValueError, match="名簿.*重複"):
        inventory((*roster, first), methods, (), {})
    with pytest.raises(ValueError, match="重複"):
        inventory(roster, (*methods, methods[0]), (), {})
    with pytest.raises(ValueError, match="孤立"):
        inventory(roster, methods, (("orphan", "claim", "sample"),), {})
    with pytest.raises(ValueError, match="重複"):
        inventory(roster, methods, (claim, claim), {})
    with pytest.raises(ValueError, match="モデルの参照"):
        inventory(roster, methods, ((second, "claim", "sample"),), {})


def test_current_inventory_keeps_both_existing_traces():
    """正本から生成した一覧に重点二条件の逆引きを載せ、未登録の条件も見せる。"""
    result = current_inventory()
    rows = {row["condition"]: row for row in result["conditions"]}
    for condition in ("REQ-066/AC-01", "REQ-027/AC-01"):
        assert rows[condition]["claim_ids"]
        for identifier in rows[condition]["claim_ids"]:
            assert result["claim_to_condition"][identifier] == condition
    assert any(row["trace_registration"] == "unregistered" for row in rows.values())
