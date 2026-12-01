"""固定した版のモデルをLambdaの実行環境ごとに一度取得してキャッシュする。"""

import hashlib
import json
import os
from functools import cache, wraps
from pathlib import Path

import boto3
from log_record import log_record
from tsugite_logging import bind_identity, enrich, lambda_entry


class WeightMismatch(ValueError):
    """The downloaded object differs from a pinned weight."""


def model_log(event, context, exc=None):
    fields = event.get("log_context", {})
    role = os.environ.get("MODEL_ROLE")
    action = None
    if isinstance(exc, WeightMismatch):
        action = "対象モデルのmanifest.jsonにあるSHA-256とS3の重みを照合する。固定版の重みを復元し、推論が成功することを確認する。"
    entry = log_record(
        "model.failure" if exc else "model.complete",
        source="model",
        operation=role,
        method="POST",
        route="/api/chat",
        failed=exc is not None,
        action=action,
        reason=type(exc).__name__ if exc else None,
        actor_id=fields.get("actor_id"),
        screen=fields.get("screen"),
        request_id=fields.get("request_id") or getattr(context, "aws_request_id", None),
    )
    payload = enrich(entry, trace_id=fields.get("trace_id"), exception=exc)
    payload.update(resource=role, model_id=os.getenv("MODEL_ID"))
    print(json.dumps(payload, ensure_ascii=False))


def model_failure(event, context, exc):
    model_log(event, context, exc)


def logged_model(handler):
    @lambda_entry
    @wraps(handler)
    def invoke(event, context):
        fields = event.get("log_context", {})
        bind_identity(fields.get("trace_id") or fields.get("request_id"), fields.get("actor_id"))
        try:
            result = handler(event, context)
            model_log(event, context)
            return result
        except Exception as exc:
            model_failure(event, context, exc)
            raise

    return invoke


@cache
def manifest():
    return json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))


def object_key(role, item):
    return f"tsugite-chat-models/{role}/{item.get('sha256', item['revision'])}/{item['name']}"


@cache
def model_file(role, name):
    item = next(item for item in manifest()[role] if item["name"] == name)
    path = Path("/tmp") / f"{role}-{name}"
    if not path.exists():
        temp = path.with_suffix(".download")
        try:
            boto3.client("s3").download_file(
                os.environ["MODEL_BUCKET"], object_key(role, item), str(temp)
            )
            if "sha256" in item:
                with temp.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != item["sha256"]:
                        raise WeightMismatch("Model checksum does not match the manifest")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    return str(path)
