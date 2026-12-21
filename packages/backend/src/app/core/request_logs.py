"""API呼び出しの記録を保存する。"""

import os
import secrets
from typing import Any
from uuid import uuid4

from app.core.auth import identify
from app.core.diagnostics import OperationalRepair, emit
from fastapi import Request
from fastapi.exception_handlers import http_exception_handler, request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm.exc import StaleDataError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.routing import Match
from tsugite_logging import parameters, resource_id


def stop_write(request: Request) -> bool:
    """停止理由が入力される、既存の二つの更新経路を識別する。"""
    return request.method == "PUT" and getattr(request.scope.get("route"), "name", "") in {
        "set_suspension",
        "change_state",
    }


def record_error(request: Request, exc: Exception, *, cause: bool = False, **fields: Any) -> None:
    """停止の診断には例外の本文・原因・DBパラメーターを含めず、分類だけ残す。"""
    if stop_write(request):
        safe = {"reason": type(exc).__name__}
        request.state.stop_diagnostics = {
            **safe,
            **({"failed": fields["failed"]} if "failed" in fields else {}),
        }
        return
    request.state.diagnostics = {
        **getattr(request.state, "diagnostics", {}),
        **fields,
        "exception": (exc.__cause__ or exc) if cause else exc,
    }


def install_request_logs(app):
    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request.state.request_id = (
            request.scope.get("aws.event", {}).get("requestContext", {}).get("requestId") or uuid4().hex
        )
        fields = {}
        try:
            if os.getenv("AWS_LAMBDA_FUNCTION_NAME") and not secrets.compare_digest(
                request.headers.get("x-tsugite-origin", ""), os.environ["ORIGIN_SECRET"]
            ):
                fields["reason"] = "origin_denied"
                result = JSONResponse({"detail": "入口を確認してください"}, 403)
            else:
                result = await call_next(request)
        except Exception as exc:
            fields.update(reason=type(exc).__name__, failed=True)
            if not stop_write(request):
                fields["exception"] = exc
            result = JSONResponse(
                {"error_code": "INTERNAL_ERROR", "detail": "サーバーでエラーが発生しました"}, 500
            )
        result.headers["X-Request-ID"] = request.state.request_id
        if request.url.path.startswith("/api/"):
            result.headers["Cache-Control"] = "no-store"
            endpoint = request.scope.get("route")
            route = getattr(endpoint, "path", None)
            params = request.path_params
            if fields.get("reason") == "origin_denied":
                for candidate in app.routes:
                    match, scope = candidate.matches(request.scope)
                    if match is Match.FULL:
                        route = getattr(scope.get("route", candidate), "path", None)
                        endpoint = scope.get("route", candidate)
                        params = scope.get("path_params", {})
                        break
            if route and route.startswith("/") and not route.startswith("/api/"):
                route = "/api" + route
            if route and route.startswith(
                ("/api/apis/{key}", "/api/invoke/{key}", "/api/requests/{key}")
            ):
                fields["asset_id"] = resource_id(params.get("key"))
            diagnostics = "stop_diagnostics" if stop_write(request) else "diagnostics"
            fields.update(getattr(request.state, diagnostics, {}))
            actor_id = getattr(request.state, "actor_id", None)
            trace_id = getattr(request.state, "trace_id", None)
            if (
                actor_id is None
                and fields.get("reason") != "origin_denied"
                and result.status_code != 401
            ):
                scheme, _, token = request.headers.get("authorization", "").partition(" ")
                if scheme.lower() == "bearer" and token.startswith("eyJ") and token.count(".") == 2:
                    try:
                        actor = await run_in_threadpool(identify, token)
                    except Exception:
                        # 任意の認証情報を照合できなくても、元の応答を返す。
                        actor_id = None
                    else:
                        actor_id, trace_id = actor.subject, actor.trace_id
            emit(
                "http.access",
                source="api",
                trace_id=trace_id,
                resource=getattr(endpoint, "name", None) or "unmatched",
                path_params=parameters(params.items(), params),
                query_params=parameters(
                    request.query_params.items(),
                    {p.alias for p in getattr(getattr(endpoint, "dependant", None), "query_params", [])},
                ),
                status=result.status_code,
                request_id=request.state.request_id,
                method=request.method,
                route=route,
                operation=getattr(request.state, "operation", None),
                screen=request.headers.get("x-tsugite-screen"),
                actor_id=actor_id,
                target_subject_id=getattr(
                    request.state, "target_subject_id", resource_id(params.get("subject"))
                ),
                **fields,
            )
        return result

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        record_error(request, exc, cause=True)
        return await http_exception_handler(request, exc)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        record_error(request, exc)
        if stop_write(request):
            # 将来の入力検証の自由記述も、理由本文と一緒に返さない。
            known = {"body", "path", "query", "key", "suspended", "stopped", "stop_reason"}
            details = [
                {
                    "type": error["type"],
                    "loc": [part for part in error["loc"] if part in known],
                    "msg": "停止設定の入力内容を確認してください",
                }
                for error in exc.errors()
            ]
            return JSONResponse({"detail": details}, 422)
        return await request_validation_exception_handler(request, exc)

    @app.exception_handler(OperationalRepair)
    async def repair(request, exc):
        record_error(request, exc, **exc.fields)
        return JSONResponse({"detail": exc.detail}, exc.status_code)

    @app.exception_handler(StaleDataError)
    @app.exception_handler(IntegrityError)
    async def conflict(request, exc):
        code = getattr(getattr(exc, "orig", None), "sqlstate", None)
        record_error(
            request,
            exc,
            reason=type(exc).__name__,
            failed=isinstance(exc, IntegrityError) and code not in (None, "23505"),
        )
        return JSONResponse({"detail": "同時に更新されました。状態を再確認してください"}, 409)

    @app.exception_handler(OperationalError)
    async def db_error(request, exc):
        code = getattr(exc.orig, "sqlstate", "")
        record_error(request, exc, reason="database_" + (code or "unavailable"), failed=True)
        status = 409 if code in {"40001", "OC000", "OC001"} else 503
        return JSONResponse({"detail": "状態を再確認してから再実行してください"}, status)
