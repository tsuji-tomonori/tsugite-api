"""サンプル商品のLambda呼び出しが障害時だけ元のエラー本文をJSONで記録する。"""

import json
import sqlite3
from unittest.mock import Mock

import pytest
from sample_api.core.database import SampleDatabase
from sample_api.main import handler


@pytest.mark.usefixtures("lambda_event_loop")
def test_sample_error_log(monkeypatch, capsys):
    """正常と該当なしでは障害通知を出さず、DB障害では実際の500の本文を記録する。"""

    def invoke(path):
        return handler(
            {
                "version": "2.0",
                "rawPath": path,
                "headers": {},
                "requestContext": {"http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1"}},
            },
            None,
        )

    assert invoke("/items")["statusCode"] == 200
    assert invoke("/items/UNKNOWN")["statusCode"] == 404
    assert [json.loads(line)["status"] for line in capsys.readouterr().out.splitlines()] == [200, 404]
    failed = Mock()
    failed.execute.side_effect = sqlite3.OperationalError("fixture")
    monkeypatch.setattr(SampleDatabase, "connection", property(lambda _: failed))
    result = invoke("/items")
    assert result["statusCode"] == 500
    record = json.loads(capsys.readouterr().out)
    assert record["stackTrace"] and record["errorType"] == "OperationalError"
    assert record["status"] == 500 and record["message"] == result["body"]


@pytest.mark.usefixtures("lambda_event_loop")
def test_sample_trusts_only_portal_role(monkeypatch, capsys):
    """ポータルの実行ロールから呼び出す場合だけセッションを引き継ぎ、商品と操作を識別できる。"""
    monkeypatch.setenv("PORTAL_RUNTIME_ROLE", "arn:aws:iam::123:role/portal")
    path = "/warehouse-stock/items/TS-01"
    for role in ("portal", "other"):
        event = {
            "version": "2.0",
            "rawPath": path,
            "rawQueryString": "password=private",
            "headers": {"x-tsugite-trace-id": "session", "x-tsugite-subject": "user-id"},
            "requestContext": {
                "requestId": "gateway",
                "http": {"path": path, "method": "GET", "sourceIp": "127.0.0.1"},
                "authorizer": {"iam": {"userArn": f"arn:aws:sts::123:assumed-role/{role}/runtime"}},
            },
        }
        assert handler(event, None)["statusCode"] == 200
        entry = json.loads(capsys.readouterr().out)
        assert (entry["trace_id"], entry["user_id"]) == (
            ("session", "user-id") if role == "portal" else ("gateway", None)
        )
        assert entry["route"] == "/warehouse-stock/items/{sku}" and entry["path_params"] == {
            "sku": "TS-01"
        }
        assert "private" not in str(entry) and entry["query_params"] == {}
