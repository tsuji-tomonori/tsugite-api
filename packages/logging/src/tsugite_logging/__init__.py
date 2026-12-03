"""各Lambdaで実行単位の識別子と、安全に記録できるリクエスト項目をそろえる。"""

import json
import logging
import os
import re
from contextvars import ContextVar
from datetime import UTC, date, datetime
from functools import wraps
from hashlib import sha256
from traceback import walk_tb
from uuid import uuid4

_context: ContextVar[dict] = ContextVar("lambda_context")

RESOURCE_IDS = frozenset(
    """
    task_key key key_id project principal subject inquiry_id unit unit_id asset_id job_id request_id
    accession bundle_code carton_code count_id currency dispatch_id hold_id inspection_id listing_id
    loan_id meter_id order_id parcel plan_id presale_id refill_id return_id room_id sku station_id
    store_code train_id wave_id
""".split()
)
NUMBERS = frozenset(
    """
    limit offset page node revision status open_offset answered_offset awaiting_offset completed_offset detail_offset minutes maximum days
    """.split()
)
FLAGS = frozenset("incoming published suspended answered inventory".split())
DATES = frozenset("start end until business_date on_or_after".split())
CHOICES = {
    "scope": {"personal", "audit"},
    "environment": {"sandbox", "staging", "production"},
    "kind": {"api", "organization", "unit", "access", "publication"},
}
PRIVATE = frozenset({"q", "username", "tag", "cursor", "source", "persona", "tail", "action"})
REVIEWED = RESOURCE_IDS | NUMBERS | FLAGS | DATES | CHOICES.keys() | PRIVATE


def resource_id(value):
    if value is None or value == "":
        return None
    value = str(value)
    if re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", value) and not value.startswith(
        ("tsu_", "tst_", "tsc_", "eyJ", "AKIA", "ASIA")
    ):
        return value
    return "[redacted]"


def parameters(items, declared):
    result = {}
    for key, raw in items:
        if key not in declared or key not in REVIEWED:
            continue
        value = str(raw)
        safe = "[redacted]"
        if key in RESOURCE_IDS:
            safe = resource_id(value)
        elif key in NUMBERS and re.fullmatch(r"-?[0-9]{1,10}", value):
            safe = value
        elif key in FLAGS and value.lower() in {"true", "false", "1", "0"}:
            safe = value.lower()
        elif value in CHOICES.get(key, ()):
            safe = value
        elif key in DATES and len(value) <= 35:
            try:
                safe = (
                    datetime.fromisoformat(value) if "T" in value else date.fromisoformat(value)
                ).isoformat()
            except ValueError:
                pass
        result[key] = safe
    return result


def lambda_entry(handler):
    @wraps(handler)
    def invoke(event, context):
        arn = getattr(context, "invoked_function_arn", "").split(":")
        qualifier = arn[7] if len(arn) == 8 else ""
        request_id = getattr(context, "aws_request_id", None) or uuid4().hex
        token = _context.set(
            {
                "lambda_name": getattr(context, "function_name", None)
                or os.getenv("AWS_LAMBDA_FUNCTION_NAME"),
                "lambda_version": getattr(context, "function_version", None)
                or os.getenv("AWS_LAMBDA_FUNCTION_VERSION"),
                "lambda_alias": qualifier
                if qualifier and not qualifier.isdigit() and qualifier != "$LATEST"
                else None,
                "lambda_request_id": request_id,
            }
        )
        root_handlers = (
            list(logging.getLogger().handlers) if os.getenv("AWS_LAMBDA_FUNCTION_NAME") else []
        )
        for sink in root_handlers:
            sink.addFilter(dependency_log)
        try:
            return handler(event, context)
        finally:
            for sink in root_handlers:
                sink.removeFilter(dependency_log)
            _context.reset(token)

    return invoke


def bind_identity(trace_id, subject):
    context = _context.get(None)
    if context is not None:
        context.update(trace_id=trace_id or context["lambda_request_id"], user_id=resource_id(subject))


def dependency_log(record):
    if record.name == "mangum.http":
        return False
    exception = record.exc_info[1] if record.exc_info else None
    fields = enrich(
        {"event": "dependency.log", "resource": record.name, "level": record.levelname},
        exception=exception,
    )
    record.msg, record.args, record.exc_info, record.exc_text = record.name, (), None, None
    for key, value in fields.items():
        setattr(record, key, value)
    return True


def session_id(claims, token):
    return claims.get("origin_jti") or claims.get("jti") or sha256(token.encode()).hexdigest()


def enrich(record, *, trace_id=None, exception=None):
    context = _context.get({})
    result = {**record, **context}
    result["timestamp"] = record.get("at") or datetime.now(UTC).isoformat()
    result["trace_id"] = (
        trace_id
        or context.get("trace_id")
        or record.get("request_id")
        or context.get("lambda_request_id")
        or uuid4().hex
    )
    for key in ("actor_id", "asset_id", "target_subject_id"):
        if key in result:
            result[key] = resource_id(result[key])
    result["user_id"] = resource_id(record.get("actor_id")) or context.get("user_id")
    if exception is not None:
        result["errorType"] = type(exception).__name__
        result["stackTrace"] = [
            f"{frame.f_code.co_filename}:{line} in {frame.f_code.co_name}"
            for frame, line in walk_tb(exception.__traceback__)
        ]
    return result


def write_event(record, *, trace_id=None, exception=None):
    print(json.dumps(enrich(record, trace_id=trace_id, exception=exception), ensure_ascii=False))
