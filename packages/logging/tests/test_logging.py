"""配布する共通ログ単体で、記録項目・機微情報・実行コンテキストの境界を検証する。"""

import json
import logging
from hashlib import sha256
from types import SimpleNamespace

import pytest
import tsugite_logging as logs
from tsugite_logging.record import log_record


def test_identity_and_parameter_privacy():
    """許可した識別子・数値・日付だけを記録し、秘密値と自由入力をマスクする。"""
    values = {
        "job_id": "job-123",
        "subject": "tsc_secret",
        "limit": "10",
        "offset": "invalid",
        "published": "True",
        "scope": "audit",
        "start": "2026-12-03",
        "end": "invalid",
        "until": "2026-12-03T01:02:03",
        "q": "private",
        "unknown": "hidden",
    }
    assert logs.parameters(values.items(), values.keys()) == {
        "job_id": "job-123",
        "subject": "[redacted]",
        "limit": "10",
        "offset": "[redacted]",
        "published": "true",
        "scope": "audit",
        "start": "2026-12-03",
        "end": "[redacted]",
        "until": "2026-12-03T01:02:03",
        "q": "[redacted]",
    }
    assert logs.parameters([("job_id", "hidden")], {}) == {}
    assert logs.resource_id(None) is None
    assert logs.session_id({"origin_jti": "session", "jti": "token"}, "raw") == "session"
    assert logs.session_id({"jti": "token"}, "raw") == "token"
    assert logs.session_id({}, "raw") == sha256(b"raw").hexdigest()


def test_invocation_restores_filters_and_context(monkeypatch, capsys):
    """実行中だけセッションと別名を付与し、例外時にもフィルターと利用者情報を戻す。"""
    sink = logging.StreamHandler()
    monkeypatch.setattr(logging.getLogger(), "handlers", [sink])
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "worker")
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_VERSION", "4")
    logs.bind_identity("unused", "unused")

    @logs.lambda_entry
    def handle(event, context):
        assert logs.dependency_log in sink.filters
        logs.bind_identity("session", "user")
        try:
            raise ValueError("private")
        except ValueError as exc:
            logs.write_event({"event": "failed", "asset_id": "tsu_secret"}, exception=exc)
            record = logging.makeLogRecord(
                {"name": "sdk", "exc_info": (ValueError, exc, exc.__traceback__)}
            )
            assert logs.dependency_log(record) and record.msg == "sdk" and record.exc_info is None
            raise

    with pytest.raises(ValueError, match="private"):
        handle(
            {},
            SimpleNamespace(
                invoked_function_arn="arn:aws:lambda:r:a:function:name:live", aws_request_id="req"
            ),
        )
    record = json.loads(capsys.readouterr().out)
    assert (record["lambda_alias"], record["lambda_name"], record["lambda_version"]) == (
        "live",
        "worker",
        "4",
    )
    assert (record["trace_id"], record["user_id"], record["asset_id"]) == (
        "session",
        "user",
        "[redacted]",
    )
    assert record["errorType"] == "ValueError" and "handle" in record["stackTrace"][-1]
    assert "private" not in str(record) and not sink.filters
    assert logs.enrich({})["user_id"] is None
    assert not logs.dependency_log(logging.makeLogRecord({"name": "mangum.http"}))

    @logs.lambda_entry
    def anonymous(event, context):
        logs.bind_identity(None, None)
        return logs.enrich({}, trace_id=event.get("trace"))

    assert anonymous({}, None)["lambda_alias"] is None
    assert anonymous({"trace": "explicit"}, None)["trace_id"] == "explicit"


def test_shared_record_levels_and_identifiers():
    """ブラウザー・API・モデルが同じ重要度、操作指示、安全な画面名と識別子を使う。"""

    def entry(**fields):
        return log_record("request", source="portal", **fields)

    assert entry(status=200, screen="api", request_id="req")["screen"] == "api"
    assert entry(request_id="tsu_private")["request_id"] is None
    assert entry(status=401)["reason"] == "http_401"
    assert entry(user_error=True)["level"] == "WARN"
    assert entry(status=500)["level"] == entry(failed=True)["level"] == "ERROR"
    assert entry(action="restore")["level"] == "CRITICAL"
    assert entry()["level"] == "INFO"
