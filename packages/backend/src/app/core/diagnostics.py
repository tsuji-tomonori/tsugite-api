"""障害の原因を記録し、運用者が定めた対処手順だけをログに載せる。"""

import json
from datetime import UTC, datetime
from time import monotonic
from typing import Literal, get_args

import httpx
import yaml
from app.core.spec_yaml import load_spec
from fastapi import HTTPException
from tsugite_logging import write_event
from tsugite_logging.record import INVOKE_ROUTE, log_record

UsageLimitKind = Literal["project_period_limit", "product_environment_shared_limit"]


def diagnostic_url(url):
    """接続先のホストと環境パスを残し、任意のパス・資格情報・クエリを伏せる。"""
    if url.scheme not in ("http", "https") or not url.host:
        return "[非表示]"
    path = url.path
    if path.rstrip("/") not in ("", "/sandbox", "/staging", "/production"):
        path = "/[非表示]/" if path.endswith("/") else "/[非表示]"
    origin = url.copy_with(username=None, password=None, path="/", query=None, fragment=None)
    return str(origin).rstrip("/") + path


def emit(
    event,
    *,
    exception=None,
    trace_id=None,
    resource=None,
    path_params=None,
    query_params=None,
    upstream_path_params=None,
    upstream_query_params=None,
    **fields,
):
    record = log_record(event, **fields)
    payload = {**record, "resource": resource or record["operation"] or event}
    if isinstance(exception, httpx.HTTPStatusError):
        response = exception.response
        upstream = {
            "method": exception.request.method,
            "url": diagnostic_url(exception.request.url),
            "status": str(response.status_code),
        }
        location = response.headers.get("location")
        if location is not None:
            try:
                upstream["location"] = diagnostic_url(exception.request.url.join(location))
            except (ValueError, httpx.InvalidURL) as invalid:
                upstream["location"] = f"[解析不能・{type(invalid).__name__}]"
        payload["upstream_http"] = upstream
    if path_params is not None:
        payload.update(path_params=path_params, query_params=query_params or {})
    if upstream_path_params is not None:
        payload.update(
            upstream_path_params=upstream_path_params, upstream_query_params=upstream_query_params
        )
    write_event(payload, trace_id=trace_id, exception=exception, stderr=True)


class InvocationTimer:
    def __init__(self):
        self.started_at = datetime.now(UTC)
        self.started = monotonic()

    def finish(self, source, screen, status, **fields):
        responded_at = datetime.now(UTC)
        elapsed = round((monotonic() - self.started) * 1000)
        return {
            "at": responded_at,
            "duration_ms": elapsed,
            "diagnostics": invocation_details(
                source, screen, status, started_at=self.started_at, responded_at=responded_at, **fields
            ),
        }


def invocation_details(
    source,
    screen,
    status,
    *,
    started_at=None,
    responded_at=None,
    limit_kind: UsageLimitKind | None = None,
    **fields,
):
    record = log_record(
        "invoke.authorization" if source == "authorizer" else "http.access",
        source=source,
        screen=screen,
        status=status,
        **fields,
    )
    data = {
        key: record[key] for key in ("event", "source", "screen", "level", "reason", "operator_action")
    }
    if started_at is not None and responded_at is not None:
        data.update(started_at=started_at.isoformat(), responded_at=responded_at.isoformat())
    if limit_kind is not None:
        data["limit_kind"] = limit_kind
    return json.dumps(data, ensure_ascii=False)


def exported_invocation(row, data, *, personal_detail: bool = False):
    """内部の制限種別は本人詳細だけで使い、通常の出力には渡さない。"""
    record = log_record(
        "http.access", source="api", route=INVOKE_ROUTE, actor_id=row.actor, status=row.status
    )
    if row.diagnostics:
        diagnostics = json.loads(row.diagnostics)
        kind = diagnostics.pop("limit_kind", None)
        record.update(diagnostics)
        if personal_detail and row.status == 429 and kind in get_args(UsageLimitKind):
            record["reason"] = kind
    return {**record, **data}


class UsageLimitExceeded(HTTPException):
    """判明している利用上限の種類だけを既存のアクセスログへ渡す。"""

    def __init__(
        self,
        kind: UsageLimitKind,
        detail: str,
        *,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(429, detail, headers)
        self.kind = kind


class OperationalRepair(HTTPException):
    def __init__(
        self, reason, action, *, asset_id=None, detail="管理者による復旧が必要です", status=503
    ):
        super().__init__(status, detail)
        self.fields = {"reason": reason, "action": action}
        if asset_id is not None:
            self.fields["asset_id"] = asset_id


def asset_object(asset, column):
    """Decode an object stored in the catalog, preserving the row needed for a patch."""
    try:
        value = load_spec(asset.spec) if column == "spec" else json.loads(getattr(asset, column))
        if not isinstance(value, dict):
            raise ValueError("expected object")
        return value
    except (ValueError, TypeError, yaml.YAMLError) as exc:
        raise OperationalRepair(
            "invalid_asset_" + column,
            f"assets.id がログの asset_id と一致する行を特定し、{column} を登録元の正しいオブジェクトと照合して復元する。修正後に同じAPIを再確認する。",
            asset_id=asset.id,
        ) from exc
