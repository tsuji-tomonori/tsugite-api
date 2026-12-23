"""利用権を確認し上流APIの操作を呼び出す。"""

import re
from typing import Annotated

from app.apis.consumer.keys import invoker
from app.apis.organization.alerts import ObservedPeriodLimit, admit
from app.authorization.invocation import authorize
from app.core.auth import Actor
from app.core.catalog import event, record
from app.core.credential_policy import check_operation
from app.core.diagnostics import InvocationTimer, OperationalRepair, UsageLimitExceeded, asset_object
from app.core.openapi import path_items
from app.core.releases import executed_spec_release
from app.core.upstream_limits import reserve_upstream
from app.core.workspace import (
    attribute,
    private_project,
    resolve_target,
    retired_units,
    workspace_targets,
)
from app.dependencies import DB
from app.integrations.upstream import MAX_BODY, dispatch
from app.schemas.catalog.fields import Env
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from starlette.concurrency import run_in_threadpool
from tsugite_db.models import AccessLog, AssetRoute
from tsugite_logging import parameters

router = APIRouter()


def operation_template(spec: dict, method: str, path: str) -> str | None:
    parts = path.split("/")[1:]
    if any(p in {".", ".."} or not re.fullmatch(r"[A-Za-z0-9_~.\-]*", p) for p in parts):
        return None
    # Prefer a literal OpenAPI path over a templated path.
    patterns = dict(path_items(spec))
    if path in patterns:
        return path if method.lower() in patterns[path] else None
    for template, ops in patterns.items():
        segments = template.split("/")[1:]
        if len(segments) == len(parts) and all(
            s == p or (p and re.fullmatch(r"\{[^{}]+\}", s)) for s, p in zip(segments, parts)
        ):
            return template if method.lower() in ops else None
    return None


def invocation_asset(db, key):
    root, separator, selected = key.partition("~")
    edition = selected if separator else root
    asset_id = db.scalar(select(AssetRoute.asset_id).where(AssetRoute.slug == edition))
    asset = record(db, asset_id or edition)
    if separator and (not asset.version_root or asset.version_root != root):
        raise HTTPException(404, "指定した商品の版が見つかりません")
    return asset


#: 接続先APIに{method}リクエストを転送する
@router.api_route(
    "/invoke/{key}/{environment}/{project}/{tail:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
    openapi_extra={
        "x-design-proxy": True,
        "description": "転送先に登録されたOpenAPIの操作に従います。短期アクセストークン（tst_）、共有キー、または登録済みマシンクライアントのCognitoアクセストークンをBearerで渡します。短期トークンには追加のキーヘッダーを併用できません。本人限定キーを使う場合は本人のトークンとX-API-Key、ポータルで選択したキーを使う場合は同一ブラウザーのセッションCookie、本人のトークンとX-Tsugite-Key-Idを渡します。",
        "parameters": [
            {
                "in": "header",
                "name": key,
                "required": False,
                "schema": {"type": "string"},
                "description": desc,
            }
            for key, desc in [
                #: APIキーの秘密値
                ("X-API-Key", "キーの秘密値。X-Tsugite-Key-Idと排他。"),
                #: ポータルで選んだ認証情報の識別子
                ("X-Tsugite-Key-Id", "ポータルで選択したキーのID。X-API-Keyと排他。"),
                #: 送信するデータの形式
                ("Content-Type", "転送ボディのメディアタイプ。省略時はapplication/json。"),
            ]
        ],
    },
)
async def invoke(
    #: 呼び出すAPIの識別名または従来の識別子
    key: str,
    #: 提供環境
    environment: Env,
    #: 利用プロジェクトの識別子
    project: str,
    #: 転送先の操作パス
    tail: str,
    request: Request,
    actor: Annotated[Actor, Depends(invoker)],
    db: DB,
):
    timer = InvocationTimer()
    asset = invocation_asset(db, key)
    project = retired_units(db).get(project, project)
    member_project = (
        project if project in actor.projects or project == private_project(actor.subject) else ""
    )

    release_number: int | None = None
    spec_version: str | None = None
    approval_basis: str | None = None
    approval_request_id: str | None = None

    def log_result(status, *, period_rejection_ref=None, **fields):
        attribute(db, request.state.request_id, actor, member_project)
        db.add(
            AccessLog(
                request_id=request.state.request_id,
                actor=actor.subject,
                owner=asset.owner,
                asset_id=asset.id,
                project=member_project,
                environment=environment,
                key_id=actor.key_id or None,
                method=request.method,
                operation=getattr(request.state, "operation", "") or "",
                status=status,
                spec_release_number=release_number,
                spec_api_version=spec_version,
                approval_basis=approval_basis,
                approval_request_id=approval_request_id,
                period_rejection_ref=period_rejection_ref,
                **timer.finish("api", request.headers.get("x-tsugite-screen"), status, **fields),
            )
        )

    try:
        authorize(db, asset, project, environment, actor)
        path = "/" + tail
        spec = asset_object(asset, "spec")
        request.state.operation = operation_template(spec, request.method, path)
        if request.state.operation is None:
            raise HTTPException(404, "OpenAPIに定義されていない操作です")
        item = dict(path_items(spec))[request.state.operation]
        operation = item[request.method.lower()]
        declared = {
            p["name"]
            for p in [*item.get("parameters", []), *operation.get("parameters", [])]
            if isinstance(p, dict) and p.get("in") == "query" and "name" in p
        }
        parts = {
            segment[1:-1]: value
            for segment, value in zip(request.state.operation.split("/"), path.split("/"), strict=True)
            if segment.startswith("{") and segment.endswith("}")
        }
        request.state.diagnostics = {
            **getattr(request.state, "diagnostics", {}),
            "upstream_path_params": {k: "[redacted]" for k in parts},
            "upstream_query_params": {k: "[redacted]" for k in declared if k in request.query_params},
        }
        check_operation(
            db,
            asset,
            actor,
            request.method + " " + request.state.operation,
            project,
            environment=environment,
        )
        target_name = asset_object(asset, "targets").get(environment)
        binding = resolve_target(workspace_targets(db), target_name, asset.owner, environment)
        if not binding:
            raise OperationalRepair(
                "invalid_target_binding",
                "対象APIのassets.targetsと配備済み接続先の所有者・環境を照合し、正しい接続設定を復元する。対象環境で呼び出しを確認する。",
                asset_id=asset.id,
                detail="接続先を利用できません",
            )
        if binding.sign_gateway:
            request.state.diagnostics["upstream_path_params"].update(parameters(parts.items(), parts))
            request.state.diagnostics["upstream_query_params"].update(
                parameters(request.query_params.items(), declared)
            )
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > MAX_BODY:
                raise HTTPException(413, "送信サイズが上限を超えました")
        headers = {
            "content-type": request.headers.get("content-type", "application/json"),
            "x-tsugite-project": project,
            "x-tsugite-subject": actor.subject,
            "x-request-id": request.state.request_id,
            "x-tsugite-trace-id": actor.trace_id or request.state.request_id,
        }
        asset_id, revision = asset.id, asset.revision
        # 受信中に確定した利用権の取消を、前の読み取り状態から引き継がない。
        db.rollback()
        for attempt in range(4):
            try:
                asset = record(db, asset_id)
                if asset.revision != revision:
                    raise HTTPException(409, "商品設定が変更されました")
                effective = authorize(db, asset, project, environment, actor)
                check_operation(
                    db,
                    asset,
                    actor,
                    request.method + " " + request.state.operation,
                    project,
                    environment=environment,
                )
                admit(db, request, actor, asset, project, environment)
                reserve_upstream(db, asset_id, environment)
                version = executed_spec_release(db, asset)
                api_version = (
                    asset_object(asset, "spec").get("info", {}).get("version")
                    if version is not None
                    else None
                )
                basis, decision = None, None
                if effective is not None and effective.approval_revision == effective.revision:
                    basis, decision = effective.approval_basis, effective.approval_request_id
                event(db, request, actor, asset, "invoke.start", project, environment, request.method)
                db.commit()
                release_number, approval_basis, approval_request_id = version, basis, decision
                spec_version = api_version if isinstance(api_version, str) else None
                break
            except HTTPException:
                db.rollback()
                raise
            except OperationalError as exc:
                db.rollback()
                if getattr(exc.orig, "sqlstate", "") not in {"40001", "OC000", "OC001"}:
                    raise
                if attempt == 3:
                    raise HTTPException(
                        429, "送信枠の予約が競合しました", headers={"Retry-After": "1"}
                    ) from exc
        result = await run_in_threadpool(
            dispatch,
            binding,
            request.method,
            (asset.base_path or "") + path,
            request.url.query,
            bytes(body),
            headers,
        )
    except HTTPException as exc:
        event(
            db,
            request,
            actor,
            asset,
            "invoke.denied" if exc.status_code in (403, 429) else "invoke.error",
            member_project,
            environment,
            str(exc.status_code),
        )
        if isinstance(exc, UsageLimitExceeded):
            log_result(
                exc.status_code,
                limit_kind=exc.kind,
                period_rejection_ref=(
                    f"{exc.generation}:{exc.window}" if isinstance(exc, ObservedPeriodLimit) else None
                ),
            )
        else:
            log_result(exc.status_code, **(exc.fields if isinstance(exc, OperationalRepair) else {}))
        db.commit()
        raise
    except Exception as exc:
        request.state.diagnostics = {**getattr(request.state, "diagnostics", {}), "exception": exc}
        db.rollback()
        event(db, request, actor, asset, "invoke.error", member_project, environment, "502")
        log_result(502)
        db.commit()
        raise HTTPException(502, "接続先と通信できませんでした") from exc
    log_result(result.status_code)
    event(db, request, actor, asset, "invoke.end", project, environment, str(result.status_code))
    db.commit()
    return result
