"""HTTP受付用とワーカー用のLambdaで非同期ジョブを共有し、保存した処理結果をAPIに返す。"""

import json
import os
from dataclasses import asdict
from functools import cache
from hashlib import sha256
from time import time
from typing import Any, Protocol, cast

import boto3
from app.core.auth import Actor
from app.core.catalog_visibility import visible_collection
from app.core.chat_search import ask
from app.core.diagnostics import OperationalRepair, emit
from app.schemas.chat import ChatJobId
from botocore.config import Config
from botocore.exceptions import ClientError
from sqlalchemy.orm import Session
from tsugite_db.session import engine
from tsugite_logging import bind_identity, lambda_entry
from tsugite_logging.record import SCREENS

JOB_SECONDS = 150
JOB_TTL = 900
FAILED = {"kind": "error", "answer": "回答を準備できませんでした。時間をおいて再度お試しください。"}
SETS = ("projects", "owners", "departments", "leads", "titles", "base_projects")


class JobTable(Protocol):
    def get_item(self, *, Key: dict[str, str], ConsistentRead: bool) -> dict[str, Any]: ...
    def put_item(self, *, Item: dict[str, Any], **conditions: object) -> object: ...
    def update_item(
        self, *, Key: dict[str, str], UpdateExpression: str, **conditions: object
    ) -> object: ...


class DynamoResource(Protocol):
    def Table(self, name: str) -> JobTable: ...


class RateLimited(Exception):
    pass


@cache
def table() -> JobTable:
    dynamodb = cast(DynamoResource, boto3.resource("dynamodb"))
    return dynamodb.Table(os.environ["CHAT_TABLE"])


@cache
def lambda_client():
    return boto3.client(
        "lambda",
        config=Config(connect_timeout=3, read_timeout=70, retries={"total_max_attempts": 1}),
    )


def key_for(subject: str, job_id: ChatJobId) -> str:
    return "job/" + sha256(subject.encode()).hexdigest() + "/" + str(job_id)


def submit(question, actor, job_id, request_id=None, screen=None):
    key = key_for(actor.subject, job_id)
    data = asdict(actor)
    trace_id = data.pop("trace_id")
    data.pop("metadata_leads", None)
    data["metadata"] = {key: sorted(values) for key, values in actor.metadata.items()}
    for name in SETS:
        data[name] = sorted(data[name])
    now = int(time())
    if table().get_item(Key={"pk": key}, ConsistentRead=True).get("Item"):
        return
    try:
        table().put_item(
            Item={"pk": key.rsplit("/", 1)[0], "expires": now + 4},
            ConditionExpression="attribute_not_exists(pk) OR #ttl <= :now",
            ExpressionAttributeNames={"#ttl": "expires"},
            ExpressionAttributeValues={":now": now},
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        raise RateLimited from exc
    table().put_item(
        Item={"pk": key, "question": question, "deadline": now + JOB_SECONDS, "expires": now + JOB_TTL}
    )
    try:
        #: 接続先関数の実行（Lambda） / 非同期のチャット処理を開始
        lambda_client().invoke(
            FunctionName=os.environ["CHAT_WORKER"],
            InvocationType="Event",
            Payload=json.dumps(
                {
                    "key": key,
                    "question": question,
                    "actor": data,
                    "trace_id": trace_id or request_id,
                    "request_id": request_id,
                    "screen": screen if screen in SCREENS else None,
                }
            ).encode(),
        )
    except Exception:
        store(key, FAILED)
        raise


def answer(job, include_question):
    result = json.loads(job["result"])
    if include_question and result.get("kind") == "catalog" and "question" in job:
        result["question"] = job["question"]
    return result


def status(subject, job_id, *, include_question=False):
    job = table().get_item(Key={"pk": key_for(subject, job_id)}, ConsistentRead=True).get("Item")
    if not job or job["expires"] <= time():
        return None
    if "result" in job:
        return answer(job, include_question)
    if job["deadline"] > time():
        return {}
    key = key_for(subject, job_id)
    store(key, FAILED)
    settled = table().get_item(Key={"pk": key}, ConsistentRead=True).get("Item")
    if not settled or settled["expires"] <= time():
        return None
    return answer(settled, include_question)


def store(key, result):
    try:
        table().update_item(
            Key={"pk": key},
            UpdateExpression="SET #result = :result",
            ConditionExpression="attribute_exists(pk) AND attribute_not_exists(#result)",
            ExpressionAttributeNames={"#result": "result"},
            ExpressionAttributeValues={":result": json.dumps(result, ensure_ascii=False)},
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise


def models(role: str, data: dict[Any, Any], **fields) -> dict:
    name = os.environ.get("CHAT_" + role.upper())
    if not name:
        return {}
    failure = None
    try:
        #: 接続先関数の実行（Lambda） / 指定された役割のモデルを呼び出す
        invocation = lambda_client().invoke(
            FunctionName=name,
            Payload=json.dumps(
                {**data, "log_context": fields} if fields else data, ensure_ascii=False
            ).encode(),
        )
        if not invocation.get("FunctionError"):
            payload = json.load(invocation["Payload"])
            if isinstance(payload, dict):
                return payload
        reason = "model_response_invalid"
    except Exception as exc:
        reason = type(exc).__name__
        failure = exc
    emit(
        "chat.model_unavailable",
        source="worker",
        route="/api/chat",
        method="POST",
        failed=True,
        operation=role,
        exception=failure,
        reason=reason,
        **fields,
    )
    return {}


@lambda_entry
def handler(event, context):
    fields = {
        "trace_id": event.get("trace_id") or event.get("request_id"),
        "actor_id": event.get("actor", {}).get("subject"),
        "request_id": event.get("request_id") or getattr(context, "aws_request_id", None),
        "screen": event.get("screen"),
    }
    bind_identity(fields["trace_id"], fields["actor_id"])
    try:
        return process(event, fields)
    except Exception as exc:
        emit(
            "chat.worker_error",
            source="worker",
            route="/api/chat",
            method="POST",
            failed=True,
            reason=type(exc).__name__,
            exception=exc,
            **fields,
        )
        raise


def process(event, fields):
    key = event["key"]
    job = table().get_item(Key={"pk": key}, ConsistentRead=True).get("Item")
    if not job or job.get("result") or job["deadline"] <= time():
        emit("chat.job_skipped", source="worker", operation="process", **fields)
        return
    data = event["actor"]
    actor = Actor(
        **{
            **data,
            **{name: frozenset(data[name]) for name in SETS},
            "metadata": {key: frozenset(values) for key, values in data.get("metadata", {}).items()},
        }
    )

    def load_assets():
        with Session(engine()) as db:
            return visible_collection(db, actor, spec=True)

    try:
        emit("chat.agent", source="worker", operation="ask", **fields)
        result = ask(
            event["question"], load_assets, actor, lambda role, data: models(role, data, **fields)
        )
    except OperationalRepair as exc:
        emit(
            "chat.worker_error",
            source="worker",
            route="/api/chat",
            method="POST",
            exception=exc,
            **exc.fields,
            **fields,
        )
        result = FAILED
    except Exception as exc:
        emit(
            "chat.worker_error",
            source="worker",
            route="/api/chat",
            method="POST",
            failed=True,
            reason=type(exc).__name__,
            exception=exc,
            **fields,
        )
        result = FAILED
    store(key, FAILED if job["deadline"] <= time() else result)
