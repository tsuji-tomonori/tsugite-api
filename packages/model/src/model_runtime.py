"""固定した版のモデルをLambdaの実行環境ごとに一度取得してキャッシュする。"""

import hashlib
import json
import os
from functools import cache, wraps
from pathlib import Path
from time import perf_counter_ns

import boto3
from tsugite_logging import bind_identity, lambda_entry, write_event
from tsugite_logging.record import log_record


class WeightMismatch(ValueError):
    """The downloaded object differs from a pinned weight."""


class InvalidModelOutput(Exception):
    """空の候補に戻して処理を続行できる推論失敗。"""


def model_log(event, context, elapsed_ns, exc=None):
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
    measurements = {"model_duration_ms": elapsed_ns / 1_000_000}
    memory = getattr(context, "memory_limit_in_mb", None)
    if memory is not None:
        measurements["model_compute_gb_seconds"] = elapsed_ns / 1_000_000_000 * int(memory) / 1024
    if role in ("generate", "tool") and event.get("prompt_id"):
        measurements["prompt_id"] = event["prompt_id"]
    write_event(
        {**entry, "resource": role, "model_id": os.getenv("MODEL_ID"), **measurements},
        trace_id=fields.get("trace_id"),
        exception=exc,
    )


def logged_model(handler):
    @lambda_entry
    @wraps(handler)
    def invoke(event, context):
        fields = event.get("log_context", {})
        bind_identity(fields.get("trace_id") or fields.get("request_id"), fields.get("actor_id"))
        event = {k: v for k, v in event.items() if k != "prompt_id"}
        start = perf_counter_ns()
        try:
            result = handler(event, context)
        except InvalidModelOutput as exc:
            model_log(event, context, perf_counter_ns() - start, exc.__cause__)
            return {}
        except Exception as exc:
            model_log(event, context, perf_counter_ns() - start, exc)
            raise
        model_log(event, context, perf_counter_ns() - start)
        return result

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
