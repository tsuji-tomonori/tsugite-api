"""合成実行と互換版確認後の本番だけで新しい設定を書き込める。"""

import pytest
from app.core.scoped_release import require_scoped_write_release, scoped_write_available
from fastapi import HTTPException


def test_scoped_release_guard_is_closed_until_live_version_matches(monkeypatch):
    """画面の可否と書込の可否は同じ条件で、Lambda内は合成フラグでも有効化しない。"""
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "synthetic-production-path")
    monkeypatch.setenv("TSUGITE_DEMO", "1")
    monkeypatch.setenv("TSUGITE_SCOPE_WRITE_FLOOR", "12")
    for version in ("", "$LATEST", "0", "11", "012", "１２"):
        monkeypatch.setenv("AWS_LAMBDA_FUNCTION_VERSION", version)
        assert scoped_write_available() is False
        with pytest.raises(HTTPException) as rejected:
            require_scoped_write_release()
        assert rejected.value.status_code == 503
    for version in ("12", "13"):
        monkeypatch.setenv("AWS_LAMBDA_FUNCTION_VERSION", version)
        assert scoped_write_available() is True
        require_scoped_write_release()
    for floor in ("", "0", "14", "not-a-number"):
        monkeypatch.setenv("TSUGITE_SCOPE_WRITE_FLOOR", floor)
        assert scoped_write_available() is False
        with pytest.raises(HTTPException):
            require_scoped_write_release()
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME")
    assert scoped_write_available() is True
    require_scoped_write_release()
    monkeypatch.delenv("TSUGITE_DEMO")
    assert scoped_write_available() is False
