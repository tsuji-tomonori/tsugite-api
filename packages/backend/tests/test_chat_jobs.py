"""同じ受付番号の再送はワーカーを増やさず、本人が有効期間内に結果を取得できる。"""

import json
from io import BytesIO
from unittest.mock import Mock
from uuid import UUID

import pytest
from app.core import chat_jobs as jobs
from app.core.auth import Actor


def test_worker_dispatch_and_result_lifecycle(monkeypatch):
    """同じ受付番号の再送はワーカーを増やさず、本人が有効期間内に結果を取得できる。"""
    table = Mock()
    invoke = Mock()
    monkeypatch.setattr(jobs, "table", lambda: table)
    monkeypatch.setattr(jobs, "lambda_client", lambda: invoke)
    monkeypatch.setattr(jobs, "time", lambda: 100)
    monkeypatch.setenv("CHAT_WORKER", "worker")
    actor = Actor("利用者", frozenset(["project"]), frozenset(), False, False)
    key = jobs.key_for(actor.subject, "request")
    rows = {}
    table.get_item.side_effect = lambda Key, ConsistentRead: {"Item": rows.get(Key["pk"])}
    table.put_item.side_effect = lambda Item, **kwargs: rows.update({Item["pk"]: Item})
    jobs.submit("検索", actor, "request")
    jobs.submit("検索", actor, "request")
    invoke.invoke.assert_called_once()
    payload = json.loads(invoke.invoke.call_args.kwargs["Payload"])
    assert payload["key"] == key
    assert payload["actor"]["projects"] == ["project"]
    assert invoke.invoke.call_args.kwargs["InvocationType"] == "Event"
    assert jobs.status(actor.subject, "request") == {}
    assert jobs.status("別の利用者", "request") is None

    def answer(question, load_assets, viewer, models):
        assert question == "検索" and viewer == actor
        return {"kind": "catalog", "keys": ["api"]}

    monkeypatch.setattr(jobs, "ask", answer)
    jobs.handler(payload, None)
    update = table.update_item.call_args.kwargs
    assert update["Key"] == {"pk": key}
    assert "attribute_not_exists(#result)" in update["ConditionExpression"]
    rows[key]["result"] = update["ExpressionAttributeValues"][":result"]
    assert jobs.status(actor.subject, "request") == {"kind": "catalog", "keys": ["api"]}
    jobs.handler(payload, None)
    table.update_item.assert_called_once()
    monkeypatch.setattr(jobs, "time", lambda: 100 + jobs.JOB_TTL)
    assert jobs.status(actor.subject, "request") is None


def test_worker_model_result_and_unavailable_model(monkeypatch):
    """モデルの辞書応答を返し、設定漏れ・関数エラー・壊れた応答では空の候補で処理を続ける。"""
    client = Mock()
    monkeypatch.setattr(jobs, "lambda_client", lambda: client)
    monkeypatch.delenv("CHAT_TOOL", raising=False)
    assert jobs.models("tool", {}) == {}
    client.invoke.assert_not_called()
    monkeypatch.setenv("CHAT_TOOL", "query-model")
    client.invoke.side_effect = [
        {"Payload": BytesIO(b'{"query":"api"}')},
        {"FunctionError": "Unhandled"},
        {"Payload": BytesIO(b"[]")},
        {"Payload": BytesIO(b"invalid")},
    ]
    assert jobs.models("tool", {"question": "検索"}) == {"query": "api"}
    assert client.invoke.call_args.kwargs["FunctionName"] == "query-model"
    assert json.loads(client.invoke.call_args.kwargs["Payload"]) == {"question": "検索"}
    for _ in range(3):
        assert jobs.models("tool", {}) == {}


def test_expired_job_returns_error_without_invoking_models(monkeypatch):
    """期限ちょうどのジョブは失敗として返し、遅れて届いたワーカーが上書きしない。"""
    table = Mock()
    expired = {"deadline": 100, "expires": 200}
    table.get_item.side_effect = [
        {"Item": expired},
        {"Item": {**expired, "result": json.dumps(jobs.FAILED)}},
        {"Item": expired},
    ]
    monkeypatch.setattr(jobs, "table", lambda: table)
    monkeypatch.setattr(jobs, "time", lambda: 100)
    assert jobs.status("subject", "request") == jobs.FAILED
    jobs.handler({"key": jobs.key_for("subject", "request")}, None)
    table.update_item.assert_called_once()


def test_concurrent_submission_and_result_updates(monkeypatch):
    """重複した受付を抑止し、結果保存が競合した場合だけ先に書き込まれた結果を維持する。"""
    import pytest
    from botocore.exceptions import ClientError

    table = Mock()
    table.get_item.return_value = {}
    monkeypatch.setattr(jobs, "table", lambda: table)
    actor = Actor("利用者", frozenset(), frozenset(), False, False)
    for code in ("ConditionalCheckFailedException", "ServiceUnavailable"):
        error = ClientError({"Error": {"Code": code}}, "Write")
        table.put_item.side_effect = table.update_item.side_effect = error
        if code == "ConditionalCheckFailedException":
            with pytest.raises(jobs.RateLimited):
                jobs.submit("質問", actor, "request")
            jobs.store("key", {})
        else:
            with pytest.raises(ClientError, match="ServiceUnavailable"):
                jobs.submit("質問", actor, "request")
            with pytest.raises(ClientError, match="ServiceUnavailable"):
                jobs.store("key", {})
    assert table.put_item.call_count == table.update_item.call_count == 2


@pytest.mark.parametrize(
    "interface",
    (
        pytest.param(
            "submit",
            id="submit",
            marks=pytest.mark.case_detail("起動例外を保存後に同じ例外を呼び出し側へ返す。"),
        ),
        pytest.param(
            "http",
            id="http",
            marks=pytest.mark.case_detail(
                "本人への受付は成功でなく503、同じ受付番号の照会は失敗結果になる。"
            ),
        ),
    ),
)
def test_worker_dispatch_failure_persists_retry_result(monkeypatch, portal, record_property, interface):
    """ワーカーの起動に失敗したときは失敗結果を保存し、受付側へ起動例外を返す。"""
    from app.schemas.chat import ChatJobId
    from botocore.exceptions import EndpointConnectionError

    from tests.support.catalog import headers

    table, queue = Mock(), Mock()
    failure = EndpointConnectionError(endpoint_url="https://example.invalid")
    queue.invoke.side_effect = failure
    rows = {}
    table.get_item.side_effect = lambda Key, **kwargs: {"Item": rows.get(Key["pk"])}
    table.put_item.side_effect = lambda Item, **kwargs: rows.update({Item["pk"]: Item.copy()})

    def update(Key, ExpressionAttributeValues, **kwargs):
        rows[Key["pk"]]["result"] = ExpressionAttributeValues[":result"]

    table.update_item.side_effect = update
    monkeypatch.setattr(jobs, "time", lambda: 100)
    monkeypatch.setattr(jobs, "table", lambda: table)
    monkeypatch.setattr(jobs, "lambda_client", lambda: queue)
    monkeypatch.setenv("CHAT_WORKER", "synthetic-worker")
    actor = Actor("consumer", frozenset(), frozenset(), False, False)
    job_id = ChatJobId(UUID(int=96))
    key = jobs.key_for(actor.subject, job_id)
    raised = None
    if interface == "submit":
        try:
            jobs.submit("検索", actor, job_id)
        except EndpointConnectionError as error:
            raised = error
    else:
        authorized = headers(portal, "consumer")
        reply = portal.post(
            "/api/chat", headers=authorized, json={"job_id": str(job_id), "question": "検索"}
        )

    assert queue.invoke.call_count == 1, "[worker-dispatch-invoke-count]"
    event = queue.invoke.call_args.kwargs
    assert event["InvocationType"] == "Event" and json.loads(event["Payload"])["key"] == key, (
        "[worker-dispatch-event-job]"
    )
    assert (
        table.update_item.call_count == 1
        and json.loads(rows.get(key, {}).get("result", "null")) == jobs.FAILED
    ), "[worker-dispatch-failure-state] 同じ受付番号に失敗が保存されていない"
    record_property("stored_job_result", "error")
    if interface == "submit":
        assert raised is failure, "[worker-dispatch-caller-exception] 元の起動例外が伝わっていない"
        record_property("caller_exception", type(raised).__name__)
    else:
        assert reply.status_code == 503, f"[worker-dispatch-http-unavailable] {reply.status_code}"
        assert reply.json()["detail"] == "チャットに接続できませんでした"
        result = portal.get("/api/chat", headers=authorized, params={"job_id": str(job_id)})
        assert (result.status_code, result.json().get("kind"), result.json().get("answer")) == (
            200,
            jobs.FAILED["kind"],
            jobs.FAILED["answer"],
        ), "[worker-dispatch-http-status] 同じ受付番号で失敗結果を照会できない"
        record_property("submission_http_status", reply.status_code)
        record_property("poll_http_status", result.status_code)


def test_unknown_job_and_worker_storage_failure(monkeypatch):
    """消えたジョブは処理せず、保存先の障害は要求識別子を記録して再送可能にする。"""
    import pytest

    table, emit = Mock(), Mock()
    table.get_item.side_effect = [{}, OSError("storage")]
    monkeypatch.setattr(jobs, "table", lambda: table)
    monkeypatch.setattr(jobs, "emit", emit)
    event = {"key": "absent", "request_id": "r-1"}
    assert jobs.handler(event, None) is None
    table.update_item.assert_not_called()
    with pytest.raises(OSError, match="storage"):
        jobs.handler(event, None)
    assert emit.call_args.kwargs["request_id"] == "r-1"
    assert emit.call_args.kwargs["reason"] == "OSError"
