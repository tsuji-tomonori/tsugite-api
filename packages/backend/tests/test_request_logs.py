"""HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from app.core.diagnostics import asset_object, exported_invocation, invocation_details
from app.core.request_logs import install_request_logs
from fastapi import FastAPI, HTTPException, Request
from httpx import ASGITransport, AsyncClient


@pytest.fixture
def logged_api(monkeypatch, capsys):
    app = FastAPI()
    install_request_logs(app)
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)

    @app.get("/api/apis/{key}")
    async def detail(key: str, request: Request, case: int = 0):
        request.state.actor_id = "actor-1"
        if case == 1:
            raise HTTPException(403, "private message")
        if case == 2:
            raise RuntimeError("private message")
        if case == 3:
            asset_object(SimpleNamespace(id=key, spec="private message"), "spec")
        return {"ok": True}

    async def get(path, **kwargs):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.get(path, **kwargs)

    return get, capsys


def last(sink):
    return json.loads(sink.readouterr().err)


def test_upstream_redirect_diagnostics(capsys):
    """上流の307と転送前後の環境パスを識別し、個別パス・クエリ・資格情報を出力しない。"""
    from app.core.diagnostics import diagnostic_url, emit

    request = httpx.Request("HEAD", "https://name:private@sample.test/sandbox?key=private")
    response = httpx.Response(307, headers={"location": "/sandbox/?token=private"}, request=request)
    with pytest.raises(httpx.HTTPStatusError) as failure:
        response.raise_for_status()
    emit("http.access", source="api", status=502, exception=failure.value)
    entry = last(capsys)
    assert entry["upstream_http"] == {
        "method": "HEAD",
        "url": "https://sample.test/sandbox",
        "status": "307",
        "location": "https://sample.test/sandbox/",
    }
    assert entry["status"] == 502 and "private" not in json.dumps(entry)
    assert diagnostic_url(httpx.URL("https://sample.test/private/")) == "https://sample.test/[非表示]/"


@pytest.mark.parametrize(
    ("case", "status", "level"),
    [
        pytest.param(0, 200, "INFO", marks=pytest.mark.case_detail("正常に応答した呼び出しを記録する")),
        pytest.param(
            1, 403, "WARN", marks=pytest.mark.case_detail("権限不足の呼び出しを利用者起因に分類する")
        ),
        pytest.param(
            2, 500, "ERROR", marks=pytest.mark.case_detail("未処理例外をサーバー障害に分類する")
        ),
        pytest.param(
            3,
            503,
            "CRITICAL",
            marks=pytest.mark.case_detail("保存仕様が壊れたときにデータ修正の手順を残す"),
        ),
        pytest.param(
            "bad",
            422,
            "WARN",
            marks=pytest.mark.case_detail("入力値の型が違うときに利用者起因に分類する"),
        ),
    ],
)
def test_http_log(logged_api, case, status, level):
    """HTTPの結果と原因から重要度を決め、対象APIと画面を安全に記録する。"""
    api, sink = logged_api
    response = asyncio.run(
        api(
            "/api/apis/asset-1",
            params={"case": case, "password": "private message"},
            headers={"Authorization": "Bearer private message", "X-Tsugite-Screen": "api"},
        )
    )
    entry = last(sink)
    assert entry["status"] == response.status_code == status
    assert entry["level"] == level
    assert entry["asset_id"] == "asset-1" and entry["route"] == "/api/apis/{key}"
    assert entry["screen"] == "api" and entry["method"] == "GET"
    assert entry["actor_id"] == (None if status == 422 else "actor-1")
    assert entry["request_id"] == response.headers["X-Request-ID"]
    assert entry["at"].endswith("+00:00")
    assert "private message" not in json.dumps(entry)
    if case == 2:
        assert any("test_request_logs.py:" in frame for frame in entry["stackTrace"])
    if level == "CRITICAL":
        assert entry["reason"] == "invalid_asset_spec"
        assert all(word in entry["operator_action"] for word in ("assets", "asset_id", "spec", "復元"))
        assert "assets" not in response.text
    else:
        assert entry["operator_action"] is None


def test_origin_denial(logged_api, monkeypatch):
    """入口で拒否しても追跡IDを返し、未検証の利用者や画面を記録しない。"""
    api, sink = logged_api
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "api")
    monkeypatch.setenv("ORIGIN_SECRET", "origin-secret")
    response = asyncio.run(api("/api/apis/asset-1", headers={"X-Tsugite-Screen": "private message"}))
    entry = last(sink)
    assert entry["level"] == "WARN" and entry["reason"] == "origin_denied"
    assert entry["request_id"] == response.headers["X-Request-ID"]
    assert entry["actor_id"] is None and entry["screen"] is None
    assert entry["route"] == "/api/apis/{key}" and entry["asset_id"] == "asset-1"


def test_export_preserves_repair():
    """履歴の出力時にも記録時点の復旧手順を保ち、旧形式の行も読み出せる。"""
    row = SimpleNamespace(
        actor="operator",
        status=503,
        diagnostics=invocation_details(
            "api", "api", 503, reason="invalid_asset_spec", action="assets.specを復元する"
        ),
    )
    data = {"at": "2026-11-22T00:00:00+00:00", "asset_id": "asset-1", "status": 503}
    event = exported_invocation(row, data)
    assert event["level"] == "CRITICAL" and event["operator_action"] == "assets.specを復元する"
    assert event["screen"] == "api" and event["at"] == data["at"] and event["actor_id"] == "operator"
    row.diagnostics = None
    historical = exported_invocation(row, data)
    assert historical["level"] == "ERROR" and historical["operator_action"] is None


def test_member_partial_deletion(monkeypatch, capsys):
    """ポータル停止後のCognito障害では、操作した管理者と対象利用者を分けて復旧方法を記録する。"""
    from app.apis.organization import members
    from app.core.auth import Actor, demo_token
    from botocore.exceptions import ClientError
    from tsugite_db.models import Member

    app = FastAPI()
    install_request_logs(app)
    monkeypatch.setenv("TSUGITE_DEMO", "1")
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    monkeypatch.setattr(members, "local_demo", lambda: False)
    monkeypatch.setattr(members, "pool", lambda: "pool")
    identity = Mock()
    identity.admin_get_user.return_value = {"UserAttributes": [{"Name": "sub", "Value": "target-user"}]}
    identity.admin_delete_user.side_effect = ClientError(
        {"Error": {"Code": "InternalErrorException"}}, "Delete"
    )
    monkeypatch.setattr(members, "identity_client", lambda: identity)
    row = Member(subject="target-user", username="private@example.test", deleted=False)
    db = Mock()
    db.info = {}
    db.get.side_effect = lambda model, _: row if model is Member else None

    @app.delete("/api/members/{subject}")
    async def remove(subject: str, request: Request):
        from app.core.auth import identify

        actor: Actor = identify(request.headers["authorization"].removeprefix("Bearer "))
        request.state.actor_id = actor.subject
        return members.remove_member(subject, request, actor, db)

    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.delete(
                "/api/members/target-user",
                headers={
                    "Authorization": "Bearer " + demo_token("admin"),
                    "X-Tsugite-Screen": "members",
                },
            )

    response = asyncio.run(run())
    assert row.deleted and response.status_code == 503
    entry = last(capsys)
    assert (entry["level"], entry["actor_id"], entry["target_subject_id"]) == (
        "CRITICAL",
        "admin",
        "target-user",
    )
    assert entry["screen"] == "members" and "Cognito" in entry["operator_action"]
    assert row.username not in str(entry)


def assert_question_not_logged(record, question):
    """合成の質問が構造化ログに出ていないことを確認する。"""
    assert question not in json.dumps(record, ensure_ascii=False), "[model-worker-question-private]"


def test_model_worker_privacy_guard_rejects_synthetic_text():
    """合成レコード上で、質問が残った場合と質問を含まない場合を観測点で区別する。"""
    question = "ログ専用の合成質問"
    assert_question_not_logged({"reason": "ConnectionError"}, question)
    with pytest.raises(AssertionError, match="model-worker-question-private"):
        assert_question_not_logged({"detail": {"fixture": question}}, question)


@pytest.mark.parametrize(
    ("role", "fault", "reason"),
    (
        pytest.param(
            "decision",
            False,
            "model_response_invalid",
            id="function-error",
            marks=pytest.mark.case_detail(
                "モデルの失敗応答はHTTP要求の文脈と不正応答の理由を記録する。"
            ),
        ),
        pytest.param(
            "tool",
            True,
            "ConnectionError",
            id="transport-error",
            marks=pytest.mark.case_detail(
                "接続例外は元の要求の文脈・例外型・フレームを残し、例外本文を隠す。"
            ),
        ),
    ),
)
def test_model_worker_error_has_request_context(monkeypatch, capsys, role, fault, reason):
    """モデル呼び出しの失敗を元のAPI・画面・利用者に結び付け、質問本文を記録しない。"""
    from dataclasses import asdict
    from time import time

    from app.core import chat_jobs as jobs
    from app.core.auth import Actor

    monkeypatch.setenv("CHAT_" + role.upper(), "synthetic-model")
    question = "ログ専用の合成質問"
    client = Mock()
    if fault:

        def fail(**kwargs):
            raise ConnectionError(question)

        client.invoke.side_effect = fail
    else:
        client.invoke.return_value = {"FunctionError": "Unhandled"}
    monkeypatch.setattr(jobs, "lambda_client", lambda: client)
    store = Mock()
    store.get_item.return_value = {"Item": {"deadline": time() + 60}}
    monkeypatch.setattr(jobs, "table", lambda: store)

    def ask(value, load_assets, actor, models):
        assert models(role, {"question": value}) == {}
        return {"kind": "empty"}

    monkeypatch.setattr(jobs, "ask", ask)
    actor = asdict(Actor("synthetic-actor", frozenset(), frozenset(), False, False))
    fields = {
        "trace_id": "synthetic-trace",
        "request_id": "synthetic-request",
        "screen": "home",
    }
    jobs.handler(
        {
            "key": "synthetic-job",
            "question": question,
            "actor": actor,
            **fields,
        },
        SimpleNamespace(aws_request_id="synthetic-worker-invocation"),
    )
    payload = json.loads(client.invoke.call_args.kwargs["Payload"])
    assert payload.get("log_context") == {**fields, "actor_id": "synthetic-actor"}, (
        "[model-worker-context-transfer]"
    )
    entry = next(
        row
        for line in capsys.readouterr().err.splitlines()
        if (row := json.loads(line)).get("event") == "chat.model_unavailable"
    )
    assert (entry.get("trace_id"), entry.get("request_id")) == (
        "synthetic-trace",
        "synthetic-request",
    ), "[model-worker-trace]"
    assert entry.get("screen") == "home", "[model-worker-screen]"
    assert entry.get("operation") == role, "[model-worker-role]"
    assert (entry.get("actor_id"), entry.get("user_id")) == (
        "synthetic-actor",
        "synthetic-actor",
    ), "[model-worker-actor]"
    assert (entry.get("level"), entry.get("route"), entry.get("method"), entry.get("source")) == (
        "ERROR",
        "/api/chat",
        "POST",
        "worker",
    ), "[model-worker-origin]"
    assert entry.get("reason") == reason, "[model-worker-failure-reason]"
    if fault:
        assert entry.get("errorType") == reason and any(
            line.endswith(" in fail") for line in entry.get("stackTrace", [])
        ), "[model-worker-exception-frame]"
    else:
        assert "stackTrace" not in entry and "errorType" not in entry, "[model-worker-no-fake-exception]"
    assert_question_not_logged(entry, question)


def test_packaged_model_reports_weight_repair(tmp_path, monkeypatch, capsys):
    """モデルが共通のJSON形式を使い、重み不一致時は復元作業を記録する。"""
    import importlib.util

    from packages.tools.packaging import build_chat

    monkeypatch.setattr(build_chat, "BUILD", tmp_path)
    build_chat.stage()
    for package in (tmp_path / "chat-decision", tmp_path / "chat-llm"):
        assert not (package / "tsugite_logging").exists()
    package = tmp_path / "chat-decision"
    monkeypatch.syspath_prepend(str(package))
    spec = importlib.util.spec_from_file_location("model_runtime", package / "model_runtime.py")
    runtime = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runtime)
    monkeypatch.setenv("MODEL_ROLE", "decision")
    monkeypatch.setenv("MODEL_ID", "model@revision")
    event = {"log_context": {"trace_id": "session", "actor_id": "actor", "request_id": "request"}}
    assert runtime.logged_model(lambda event, context: {"output": 1})(event, None) == {"output": 1}
    completed = json.loads(capsys.readouterr().out)
    assert (completed["event"], completed["model_id"], completed["trace_id"], completed["user_id"]) == (
        "model.complete",
        "model@revision",
        "session",
        "actor",
    )

    @runtime.logged_model
    def predict(event, context):
        raise runtime.WeightMismatch("private message")

    with pytest.raises(runtime.WeightMismatch, match="private message"):
        predict({"log_context": {"actor_id": "actor", "request_id": "trace", "screen": "home"}}, None)
    entry = json.loads(capsys.readouterr().out)
    assert entry["trace_id"] == "trace" and "stackTrace" in entry
    assert entry["level"] == "CRITICAL" and entry["source"] == "model"
    assert entry["operation"] == "decision" and "S3" in entry["operator_action"]
    assert entry["actor_id"] == "actor" and entry["request_id"] == "trace"
    assert "private message" not in str(entry)


def test_trace_fields_and_parameter_privacy(record_property):
    """リソースIDと件数を記録し、自由入力・資格情報・未定義パラメータと前回の実行情報を残さない。"""
    from tsugite_logging import bind_identity, enrich, lambda_entry, parameters

    @lambda_entry
    def run(event, context):
        if event:
            bind_identity("session", "actor")
        return enrich({"request_id": "req"}, exception=ValueError("private"))

    context = SimpleNamespace(
        function_name="worker",
        function_version="3",
        invoked_function_arn="arn:aws:lambda:r:123:function:worker:live",
        aws_request_id="invoke",
    )
    first = run(True, context)
    assert (
        first["lambda_name"],
        first["lambda_version"],
        first["lambda_alias"],
        first["lambda_request_id"],
    ) == ("worker", "3", "live", "invoke")
    assert first["trace_id"] == "session" and first["user_id"] == "actor"
    record_property("measurement", json.dumps(first, ensure_ascii=False))
    assert run(False, context)["user_id"] is None and run(False, context)["trace_id"] == "req"
    fields = {
        "key": "asset-1",
        "node": "3",
        "kind": "publication",
        "limit": "50",
        "q": "secret",
        "job_id": "tsc_secret",
        "subject": "private@example.com",
        "password": "secret",
    }
    assert parameters(fields.items(), fields) == {
        "key": "asset-1",
        "node": "3",
        "kind": "publication",
        "limit": "50",
        "q": "[redacted]",
        "job_id": "[redacted]",
        "subject": "[redacted]",
    }
