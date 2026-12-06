"""チャットが公開中の商品だけを勧め、別の利用者や取り下げ後の閲覧を拒む。"""

import json
from unittest.mock import Mock
from uuid import uuid4

from packages.frontend.src.web_app.content.guide_content import GUIDES, audiences
from tests.support.catalog import FORM, headers, publish_asset


def ask(api, actor, question):
    key = str(uuid4())
    created = api.post("/api/chat", headers=actor, json={"job_id": key, "question": question})
    assert created.status_code == 202, created.text
    return key, api.get("/api/chat", headers=actor, params={"job_id": key}).json()


def test_chat_only_returns_currently_visible_products(portal):
    """チャットが公開中の商品だけを勧め、別の利用者や取り下げ後の閲覧を拒む。"""
    provider = headers(portal, "provider")
    consumer = headers(portal, "consumer")
    public = portal.post("/api/apis", headers=provider, json=FORM).json()["id"]
    portal.post(
        "/api/apis", headers=provider, json={**FORM, "name": "在庫の下書き", "slug": "stock-draft"}
    ).raise_for_status()
    endpoint = f"/api/apis/{public}/publication"
    assert publish_asset(portal, endpoint.removesuffix("/publication"), provider).status_code == 200
    job, result = ask(portal, consumer, "在庫を確認できるAPIを探して")
    assert result["kind"] == "catalog"
    assert [row["id"] for row in result["products"]] == [public]
    assert portal.get("/api/chat", headers=provider, params={"job_id": job}).status_code == 404
    assert portal.put(endpoint, headers=provider, params={"published": False}).status_code == 200
    assert portal.get("/api/chat", headers=consumer, params={"job_id": job}).json()["kind"] == "empty"


def test_chat_cites_authored_guide_steps(portal):
    """操作の質問に実際の手順を返し、使い方ガイドを参照できる。"""
    _, result = ask(portal, headers(portal, "consumer"), "APIキーを発行する手順を教えて")
    assert result["kind"] == "manual"
    source = result["guides"][0]
    guide = next(item for item in GUIDES if item.id == "credential")
    assert "利用者" in audiences(guide) and guide.start == "keys"
    assert source == {
        "id": guide.id,
        "title": guide.title,
        "steps": list(guide.steps),
        "result": guide.result,
    }
    assert result["answer"] == guide.steps[0]
    visible = {item.id for item in GUIDES if "利用者" in audiences(item)}
    assert all(item["id"] in visible for item in result["guides"])


def test_invalid_worker_step_returns_first_visible_guide_step(portal, monkeypatch):
    """ワーカーの手順番号が文字列でも、閲覧できるガイドの最初の手順を案内する。"""
    from app.core import chat_jobs as jobs

    consumer = headers(portal, "consumer")
    key, manual = ask(portal, consumer, "APIキーを発行する手順を教えて")
    guide = manual["guides"][0]
    saved = {"kind": "manual", "answer": "", "keys": [guide["id"]], "focus": [guide["id"], "2"]}
    monkeypatch.setenv("CHAT_WORKER", "worker")
    monkeypatch.setattr(jobs, "status", lambda subject, job_id, **kwargs: saved)
    reply = portal.get("/api/chat", headers=consumer, params={"job_id": key})
    assert reply.status_code == 200
    assert reply.json()["answer"] == guide["steps"][0]


def test_inquiry_requires_explicit_submission_and_private_reply(portal):
    """問い合わせの案内だけでは未送信で、送信後の回答は本人と管理者にだけ表示する。"""
    consumer = headers(portal, "consumer")
    provider = headers(portal, "provider")
    admin = headers(portal, "admin")
    _, result = ask(portal, consumer, "運営に問い合わせたい")
    assert result["kind"] == "contact"
    assert portal.get("/api/inquiries", headers=consumer).json() == []
    identifier = uuid4()
    body = {"inquiry_id": str(identifier), "question": "利用申請の状態を調べてください"}
    for _ in range(2):
        assert portal.post("/api/inquiries", headers=consumer, json=body).status_code == 201
    assert portal.get("/api/inquiries", headers=provider).json() == []
    assert portal.get("/api/inquiries?incoming=true", headers=provider).status_code == 403
    records = portal.get("/api/inquiries?incoming=true", headers=admin).json()
    assert [row["inquiry_id"] for row in records] == [identifier.hex]
    path = f"/api/inquiries/{identifier}/reply"
    reply = {"answer": "処理は完了しています"}
    assert portal.put(path, headers=provider, json=reply).status_code == 403
    assert portal.put(path, headers=admin, json=reply).status_code == 200
    assert portal.get("/api/inquiries", headers=consumer).json()[0]["answer"] == reply["answer"]


def test_async_chat_resolves_public_product_through_worker(portal, monkeypatch):
    """APIが受け付けた質問をワーカーがDBで検索し、本人の受付番号で公開商品を取得できる。"""
    from app.core import chat_jobs as jobs

    provider = headers(portal, "provider")
    consumer = headers(portal, "consumer")
    product = portal.post("/api/apis", headers=provider, json=FORM).raise_for_status().json()["id"]
    publish_asset(portal, f"/api/apis/{product}", provider).raise_for_status()
    rows = {}
    table = Mock()
    queue = Mock()
    table.put_item.side_effect = lambda Item, **kwargs: rows.update({Item["pk"]: Item})
    table.get_item.side_effect = lambda Key, **kwargs: {"Item": rows.get(Key["pk"])}

    def save_result(Key, ExpressionAttributeValues, **kwargs):
        rows[Key["pk"]]["result"] = ExpressionAttributeValues[":result"]

    table.update_item.side_effect = save_result
    monkeypatch.setattr(jobs, "table", lambda: table)
    monkeypatch.setattr(jobs, "lambda_client", lambda: queue)
    monkeypatch.setenv("CHAT_WORKER", "worker")
    for name in ("CHAT_DECISION", "CHAT_TOOL", "CHAT_GENERATE"):
        monkeypatch.delenv(name, raising=False)

    receipt, pending = ask(portal, consumer, "在庫を確認できるAPIを探したい")
    assert pending["kind"] == "pending"
    queue.invoke.assert_called_once()
    invocation = queue.invoke.call_args.kwargs
    assert (invocation["FunctionName"], invocation["InvocationType"]) == ("worker", "Event")
    from app.core.auth import identify

    trace = identify(consumer["Authorization"].removeprefix("Bearer ")).trace_id
    event = json.loads(invocation["Payload"])
    assert trace and event["trace_id"] == trace and "trace_id" not in event["actor"]
    jobs.handler(event, None)
    params = {"job_id": receipt}
    result = portal.get("/api/chat", headers=consumer, params=params).raise_for_status().json()
    assert result["kind"] == "catalog"
    assert [row["id"] for row in result["products"]] == [product]
    report = (
        portal.get(
            "/api/catalog-interest", headers=headers(portal, "admin"), params={"asset_id": product}
        )
        .raise_for_status()
        .json()
    )
    assert [entry["question"] for entry in report["history"]] == ["在庫を確認できるAPIを探したい"]
    assert portal.get("/api/chat", headers=provider, params=params).status_code == 404
