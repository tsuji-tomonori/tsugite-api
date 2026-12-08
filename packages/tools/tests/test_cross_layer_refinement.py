"""層間詳細化の保証、反例、証跡を検査する。"""

import os
from dataclasses import replace
from pathlib import Path

import pytest

from packages.tools.design import cross_layer_refinement as model


def test_cross_layer_guarantees_connect_models_and_implementation(monkeypatch, tmp_path):
    """全保証を層間義務へ接続し、有限検査と実装適合性の範囲を生成する。"""
    model.validate()
    report = model.render()
    assert "一般化された定理証明　0件" in report
    assert "実装未証明部分" in report
    assert "SPEC_UNRESOLVED" in report
    destination = Path(os.getenv("CROSS_LAYER_REPORT", tmp_path / "cross-layer-refinement.md"))
    monkeypatch.setenv("CROSS_LAYER_REPORT", str(destination))
    model.write_report()
    assert destination.read_text() == report


def test_cross_layer_rejects_unconnected_false_and_missing_assumptions():
    """未接続・空虚・存在しない仮定を合格にしない。"""
    with pytest.raises(ValueError, match="接続されない保証"):
        model.validate(model.GUARANTEES + (model.Guarantee("ORPHAN", "孤立", "主張", "反例"),))
    broken = replace(model.GUARANTEES[0], witness="")
    with pytest.raises(ValueError, match="主張または反例が空"):
        model.validate((broken, *model.GUARANTEES[1:]))
    missing = replace(model.OBLIGATIONS[0], assumptions=("UNKNOWN",))
    with pytest.raises(ValueError, match="未接続の仮定"):
        model.validate(obligations=(missing, *model.OBLIGATIONS[1:]))


def test_cross_layer_counterexamples_cover_required_failures():
    """承認伝播・認証迂回・環境混線・失効競合・二重確定・通知活性を区別する。"""
    results = model.counterexamples()
    assert set(results) == {
        "CE-approval",
        "CE-auth",
        "CE-environment",
        "CE-finalize",
        "CE-notification",
        "CE-revocation",
    }
    assert model.revocation_race("認可時")[0] is True
    assert model.revocation_race("上流引渡し時")[0] is False
    assert model.notification_delivery(2) == "delivered"
    assert model.notification_delivery(2, False) == "stalled"
    assert "合否判定には使用しない" in results["CE-revocation"]


def test_cross_layer_report_is_required_and_published():
    """Verifyで生成し、同一コミットの要件証跡として公開する。"""
    root = Path(__file__).resolve().parents[3]
    script = (root / "tests/formal/check.sh").read_text()
    workflow = (root / ".github/workflows/check.yml").read_text()
    assert 'CROSS_LAYER_REPORT="$out/cross-layer-refinement.md"' in script
    assert "packages/tools/tests/test_cross_layer_refinement.py" in script
    assert "artifacts/formal/cross-layer-refinement.md" in workflow
    assert "evidence/cross-layer-refinement.md" in workflow
