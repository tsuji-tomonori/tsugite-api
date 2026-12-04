"""本番のHTTPと非同期処理の例外境界から、通知経路へ渡す障害ログを採取する。"""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from app.core import chat_jobs
from app.core.config import Target
from app.core.request_logs import install_request_logs
from app.integrations import upstream
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from tsugite_logging import lambda_entry


def failure_logs(monkeypatch, capsys):
    private = "private-payload-marker"
    app = FastAPI()
    install_request_logs(app)
    target = Target(owner="provider", environment="sandbox", kind="lambda", address="sample")
    client = Mock()
    monkeypatch.setattr(upstream, "aws", lambda name: client)
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)

    @app.get("/api/apis/{key}")
    def inspect_asset(key: str, scenario: str):
        if scenario == "exception":
            raise RuntimeError(private)
        if scenario == "database":
            with create_engine("sqlite://").connect() as connection:
                connection.execute(text("select * from absent where name = :name"), {"name": private})
        upstream.probe(target)

    context = SimpleNamespace(
        aws_request_id="lambda-trace",
        function_version="7",
        function_name="backend",
        invoked_function_arn="arn:aws:lambda:region:account:function:backend:live",
    )
    with TestClient(app) as portal:

        @lambda_entry
        def call(scenario, context):
            return portal.get(
                "/api/apis/asset-1",
                params={"scenario": scenario},
                headers={"Authorization": "Bearer " + private},
            )

        for scenario, error, status in (
            ("exception", RuntimeError, 500),
            ("database", None, 503),
            ("timeout", httpx.ReadTimeout, 502),
            ("external", ConnectionError, 502),
        ):
            context.aws_request_id = "lambda-" + scenario
            if error:
                client.invoke.side_effect = error(private)
            response = call(scenario, context)
            assert response.status_code == status
            entry = json.loads(capsys.readouterr().err)
            assert entry["errorType"] == (error.__name__ if error else "OperationalError")
            assert entry["asset_id"] == "asset-1"
            assert entry["request_id"] == entry["trace_id"] == response.headers["X-Request-ID"]
            assert entry["lambda_request_id"] == context.aws_request_id
            assert entry["lambda_version"] == "7" and entry["stackTrace"] and private not in str(entry)
            yield scenario, entry

    context.function_name = "worker"
    context.aws_request_id = "lambda-async"
    table = Mock()
    table.get_item.side_effect = OSError(private)
    monkeypatch.setattr(chat_jobs, "table", lambda: table)
    with pytest.raises(OSError, match=private):
        chat_jobs.handler(
            {
                "key": "job",
                "request_id": "api-parent",
                "trace_id": "session-parent",
                "question": private,
            },
            context,
        )
    entry = json.loads(capsys.readouterr().err)
    assert (
        entry["errorType"],
        entry["resource"],
        entry["lambda_request_id"],
        entry["lambda_version"],
    ) == ("OSError", "chat.worker_error", "lambda-async", "7")
    assert entry["request_id"] == "api-parent" and entry["trace_id"] == "session-parent"
    assert entry["stackTrace"] and private not in str(entry)
    yield "async", entry
