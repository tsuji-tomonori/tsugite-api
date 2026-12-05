"""互換性検査が数値差、順位の逆転、キャッシュの再計算を取りこぼさないことを検証する。"""

import pytest

from packages.model.tests.numpy_compatibility import compare


@pytest.mark.parametrize(
    ("field", "changed"),
    [
        pytest.param("vectors", [[1.00001, 0.0]], marks=pytest.mark.case_detail("許容値を超える成分差")),
        pytest.param("scores", [[0.50001]], marks=pytest.mark.case_detail("候補との類似度の変化")),
        pytest.param("ranks", [["別商品"]], marks=pytest.mark.case_detail("検索結果の入れ替わり")),
        pytest.param("cache_calls", [], marks=pytest.mark.case_detail("推論バッチの呼び出し差")),
        pytest.param("eviction_misses", [], marks=pytest.mark.case_detail("追い出し後の再計算の差")),
    ],
)
def test_numpy_comparison_detects_regression(field, changed):
    """同じ観測結果は合格し、許容値を超えた数値や検索・キャッシュの差があると失敗する。"""
    reference = {
        "numpy": "baseline",
        "vectors": [[1.0, 0.0]],
        "scores": [[0.5]],
        "ranks": [["商品"]],
        "cache_calls": [["商品"]],
        "eviction_misses": [["商品"]],
    }
    assert compare(reference, reference)["max_abs"] == 0
    with pytest.raises(AssertionError):
        compare(reference, {**reference, field: changed})
