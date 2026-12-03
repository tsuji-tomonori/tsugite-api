"""標準ライブラリを使い、ブラウザーとサーバーで共用するログ形式を定義する。"""

import re
from datetime import UTC, datetime
from typing import Any, cast, get_args

from .schema import Event, Level, LogRecord, Screen, Source, encode

INVOKE_ROUTE = "/api/invoke/{key}/{environment}/{project}/{tail:path}"

SCREENS = frozenset(get_args(Screen))


def identifier(value: object) -> str | None:
    if (
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9_:/+@.-]{1,180}", value)
        and not value.startswith(("tsu_", "tst_", "eyJ"))
    ):
        return value
    return None


def log_record(
    event: Event,
    *,
    source: Source,
    status: int | None = None,
    failed: bool = False,
    user_error: bool = False,
    action: str | None = None,
    request_id: str | None = None,
    method: str | None = None,
    route: str | None = None,
    operation: str | None = None,
    screen: str | None = None,
    actor_id: str | None = None,
    target_subject_id: str | None = None,
    asset_id: str | None = None,
    reason: str | None = None,
) -> LogRecord:
    level: Level
    if action:
        level = "CRITICAL"
    elif failed or (status is not None and status >= 500):
        level = "ERROR"
    elif user_error or (status is not None and status >= 400):
        level = "WARN"
    else:
        level = "INFO"
    if reason is None and status is not None and status >= 400:
        reason = f"http_{status}"
    return {
        "at": datetime.now(UTC).isoformat(),
        "level": level,
        "event": event,
        "source": source,
        "reason": reason,
        "request_id": identifier(request_id),
        "method": method,
        "route": route,
        "operation": operation,
        "screen": cast(Screen, screen) if screen in SCREENS else None,
        "status": status,
        "actor_id": identifier(actor_id),
        "target_subject_id": identifier(target_subject_id),
        "asset_id": identifier(asset_id),
        "operator_action": action,
    }


def write_browser_event(window: Any, record: LogRecord) -> None:
    console = getattr(window, "console", None)
    if console is not None:
        sink = console.warn if record["level"] == "WARN" else console.error
        sink(encode(record, LogRecord))
