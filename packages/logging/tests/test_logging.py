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
        "subject": "tsc_fixture",
        "limit": "10",
        "offset": "invalid",
        "published": "True",
        "scope": "audit",
        "start": "2026-12-03",
        "end": "invalid",
        "until": "2026-12-03T01:02:03",
        "q": "合成の自由入力",
        "destination": "sensitive-unit-identifier",
        "keys": "sensitive-visible-unit-list",
        "unknown": "hidden",
    }
    actual = logs.parameters(values.items(), values.keys())
    assert actual.get("subject") == "[redacted]", "[logging-parameter-credential-placeholder]"
    assert actual.get("q") == "[redacted]", "[logging-parameter-private-placeholder]"
    assert set(actual).isdisjoint({"unknown"}) and logs.parameters([("job_id", "hidden")], {}) == {}, (
        "[logging-parameter-unreviewed]"
    )
    assert actual == {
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
        "destination": "[redacted]",
        "keys": "[redacted]",
    }, "[logging-parameter-reviewed-values]"
    assert logs.resource_id(None) is None
    assert logs.session_id({"origin_jti": "session", "jti": "token"}, "synthetic") == "session"
    assert logs.session_id({"jti": "token"}, "synthetic") == "token"
    assert logs.session_id({}, "synthetic") == sha256(b"synthetic").hexdigest(), (
        "[logging-session-fingerprint]"
    )


def test_invocation_restores_handlers_and_context(monkeypatch, capsys):
    """実行中だけセッションと別名を付与し、例外時にも出力先と利用者情報を戻す。"""
    sink = logging.StreamHandler()
    monkeypatch.setattr(logging.getLogger(), "handlers", [sink])
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "worker")
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_VERSION", "4")
    logs.bind_identity("unused", "unused")

    @logs.lambda_entry
    def handle(event, context):
        assert isinstance(logging.getLogger().handlers[0], logs.DependencyHandler)
        logs.bind_identity("session", "user")
        try:
            raise ValueError("private")
        except ValueError as exc:
            logs.write_event(
                log_record("model.failure", source="model", asset_id="asset"), exception=exc
            )
            logging.getLogger("mangum.http").error("private")
            logging.getLogger("sdk").exception("private")
            raise

    with pytest.raises(ValueError, match="private"):
        handle(
            {},
            SimpleNamespace(
                invoked_function_arn="arn:aws:lambda:r:a:function:name:live", aws_request_id="req"
            ),
        )
    record, dependency = map(json.loads, capsys.readouterr().out.splitlines())
    assert dependency["event"] == "dependency.log" and dependency["resource"] == "sdk"
    assert dependency["level"] == "ERROR" and "private" not in str(dependency)
    assert (record["lambda_alias"], record["lambda_name"], record["lambda_version"]) == (
        "live",
        "worker",
        "4",
    )
    assert (record["trace_id"], record["user_id"], record["asset_id"]) == (
        "session",
        "user",
        "asset",
    )
    assert record["errorType"] == "ValueError" and "handle" in record["stackTrace"][-1]
    assert "private" not in str(record) and logging.getLogger().handlers == [sink]
    assert logs.enrich({})["user_id"] is None

    @logs.lambda_entry
    def anonymous(event, context):
        logs.bind_identity(None, None)
        return logs.enrich({}, trace_id=event.get("trace"))

    assert anonymous({}, None)["lambda_alias"] is None
    assert anonymous({"trace": "explicit"}, None)["trace_id"] == "explicit"


def test_shared_record_levels_and_identifiers():
    """ブラウザー・API・モデルが同じ重要度、操作指示、安全な画面名と識別子を使う。"""

    common = {"screen": "api", "request_id": "synthetic-request", "actor_id": "synthetic-actor"}
    action = "固定版を復元し、再実行結果を確認する。"
    for source, event in (("browser", "ui.error"), ("api", "http.access"), ("model", "model.failure")):
        normal = log_record(event, source=source, status=200, **common)
        assert {name: normal.get(name) for name in common} == common, (
            f"[logging-shared-identifiers] {source}"
        )
        unsafe = log_record(event, source=source, screen="画面の自由入力", request_id="tsu_fixture")
        assert (unsafe.get("screen"), unsafe.get("request_id")) == (None, None), (
            f"[logging-shared-unknown-screen] {source}"
        )
        warnings = log_record(event, source=source, status=401)
        repaired = log_record(event, source=source, failed=True, action=action)
        assert (
            normal.get("level"),
            warnings.get("level"),
            warnings.get("reason"),
            log_record(event, source=source, user_error=True).get("level"),
            log_record(event, source=source, status=500).get("level"),
            log_record(event, source=source, failed=True).get("level"),
            repaired.get("level"),
        ) == ("INFO", "WARN", "http_401", "WARN", "ERROR", "ERROR", "CRITICAL"), (
            f"[logging-shared-level] {source}"
        )
        assert repaired.get("operator_action") == action, f"[logging-shared-operator-action] {source}"


def test_writer_rejects_invalid_records(capsys):
    """必須項目の欠落、未知の項目、型や列挙値の違反を出力前に拒否する。"""
    record = log_record("http.access", source="api")
    missing = dict(record)
    del missing["reason"]
    for invalid in (
        missing,
        {**record, "extra": "private"},
        {**record, "event": "unknown"},
        {**record, "source": "unknown"},
        {**record, "screen": "unknown"},
        {**record, "level": "unknown"},
        {**record, "status": True},
        {**record, "path_params": {"key": 2}},
        {**record, "stackTrace": [3]},
    ):
        with pytest.raises(ValueError, match="ログの"):
            logs.write_event(invalid)
    assert capsys.readouterr().out == ""


def test_browser_writer_validates_output():
    """コンソールへ書く前にブラウザー用の必須項目・値域・追加項目を検証する。"""
    from unittest.mock import Mock

    from tsugite_logging.record import write_browser_event

    window = SimpleNamespace(console=Mock())
    record = log_record("ui.error", source="browser", failed=True)
    write_browser_event(window, record)
    assert json.loads(window.console.error.call_args.args[0]) == record
    with pytest.raises(ValueError, match="trace_id"):
        write_browser_event(window, {**record, "trace_id": "secret"})
    window.console.error.assert_called_once()
    write_browser_event(SimpleNamespace(), record)


def test_dependency_levels(capsys):
    """ライブラリの重大度を共通の四段階に収め、自由記述や引数を出力しない。"""
    handler = logs.DependencyHandler()
    for level, expected in ((10, "INFO"), (20, "INFO"), (30, "WARN"), (40, "ERROR"), (50, "CRITICAL")):
        handler.emit(logging.LogRecord("sdk", level, "", 0, "private %s", ("secret",), None))
        entry = json.loads(capsys.readouterr().out)
        assert entry["level"] == expected and entry["source"] == "dependency"
        assert "private" not in str(entry) and "secret" not in str(entry)
