"""利用者の呼び出し履歴を検索して出力する。"""

import json
from datetime import UTC, datetime
from typing import Annotated, Literal

from app.apis.organization.directory import manages, unit_condition
from app.core.diagnostics import exported_invocation
from app.core.log_queries import Range, dimension_rows
from app.core.log_visibility import business_audit_scope, led_calls
from app.core.pagination import history_page
from app.core.workspace import units
from app.dependencies import DB, User
from app.outputs.observability import AccessLog as AccessLogOutput
from app.outputs.observability import AccessLogDetail, Dimension
from app.schemas.errors import domain_errors
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import select, true, tuple_
from sqlalchemy.sql.elements import ColumnElement
from tsugite_db.models import AccessLog, Event

router = APIRouter()
LOG_FIELDS = (
    "at",
    "request_id",
    "actor",
    "key_id",
    "owner",
    "project",
    "asset_id",
    "environment",
    "method",
    "operation",
    "status",
    "duration_ms",
)


def log_condition(
    actor: User,
    db: DB,
    #: 本人のアクセスログまたは権限内の監査履歴
    scope: Literal["personal", "audit"] = "personal",
    #: 監査対象の部署・プロジェクト識別子
    unit: str = "",
):
    if scope == "personal":
        if unit:
            raise HTTPException(403, "部署・プロジェクトの指定には監査履歴を使用してください")
        return AccessLog.actor == actor.subject
    global_access = actor.admin or actor.auditor
    if not global_access and not actor.leads:
        raise HTTPException(403, "監査履歴を閲覧する権限がありません")
    if global_access and not unit:
        return true()
    tree = units(db)
    condition = true() if global_access else led_calls(tree, actor.leads)
    if unit:
        if unit not in tree or not (global_access or manages(actor, tree, unit)):
            raise HTTPException(403, "指定された範囲の監査権限がありません")
        return condition & unit_condition(tree, unit)
    return condition


LogCondition = Annotated[ColumnElement[bool], Depends(log_condition)]


def log_data(row):
    result = {k: getattr(row, k) for k in LOG_FIELDS}
    result["at"] = (
        row.at.replace(tzinfo=UTC).isoformat() if row.at.tzinfo is None else row.at.isoformat()
    )
    return result


#: API呼び出し履歴を検索する
@router.get("/access-logs", responses={**domain_errors(403), 200: {"model": list[AccessLogOutput]}})
def access_logs(
    condition: LogCondition,
    db: DB,
    response: Response,
    period: Range,
    #: 一度に取得する履歴の件数
    limit: int = Query(50, ge=1, le=50),
    #: 先頭から読み飛ばす件数
    offset: int = Query(0, ge=0),
    #: リクエスト識別子
    request_id: str = "",
    #: ページ選択用の総件数を応答ヘッダーに含めるか
    numbered: bool = False,
):
    stmt = period[2].where(condition)
    if request_id:
        stmt = stmt.where(AccessLog.request_id == request_id)
    rows = history_page(
        db,
        response,
        stmt,
        AccessLog,
        AccessLog.request_id,
        (AccessLog.at.desc(), AccessLog.request_id.asc()),
        (AccessLog.at.asc(), AccessLog.request_id.desc()),
        offset,
        limit,
        numbered,
    )
    return [log_data(row) for row in rows]


#: リクエスト識別子からAPI呼び出しの詳細を取得する
@router.get(
    "/access-logs/detail", responses={**domain_errors(403, 404), 200: {"model": AccessLogDetail}}
)
def access_log_detail(
    request: Request,
    actor: User,
    condition: LogCondition,
    db: DB,
    #: リクエスト識別子
    request_id: str,
):
    # 行の閲覧可否は既存のLogConditionで判定済み。承認への参照にも業務監査の範囲を適用する。
    personal_detail = request.query_params.get("scope", "personal") == "personal"
    stmt = select(AccessLog).where(condition, AccessLog.request_id == request_id)
    decision = None
    if personal_detail:
        row = db.scalar(stmt)
    else:
        permitted_decision = (
            select(Event.request_id)
            .where(
                Event.request_id == AccessLog.approval_request_id,
                Event.asset_id == AccessLog.asset_id,
                Event.environment == AccessLog.environment,
                Event.action == "approve",
                business_audit_scope(actor),
            )
            .correlate(AccessLog)
            .limit(1)
            .scalar_subquery()
        )
        matched = db.execute(stmt.add_columns(permitted_decision)).one_or_none()
        row, decision = matched if matched is not None else (None, None)
    if row is None:
        raise HTTPException(404, "アクセスログが見つかりません")
    data = log_data(row)
    record = exported_invocation(row, data, personal_detail=personal_detail)
    if not personal_detail:
        proof = {
            "spec_release_number": row.spec_release_number,
            "spec_api_version": row.spec_api_version,
            "approval_basis": row.approval_basis,
            "approval_request_id": decision,
        }
        data.update({key: value for key, value in proof.items() if value is not None})
    return {
        **data,
        "started_at": record.get("started_at"),
        "responded_at": record.get("responded_at"),
        "error_code": record["reason"] if row.status >= 400 else None,
    }


#: API呼び出し履歴をファイルに出力する
@router.get(
    "/access-logs/download",
    response_class=Response,
    responses={
        **domain_errors(403),
        200: {
            "description": "アクセスログ（1行1件のJSON）",
            "content": {"application/x-ndjson": {"schema": {"type": "string"}}},
            "headers": {
                #: ダウンロード時の保存方法・ファイル名
                "Content-Disposition": {
                    "schema": {"type": "string"},
                    "description": "保存用のファイル名",
                },
                #: 次のページの開始位置
                "X-Next-Cursor": {"schema": {"type": "string"}, "description": "次ページがある場合のみ"},
            },
        },
    },
)
def download(
    condition: LogCondition,
    db: DB,
    period: Range,
    #: リクエスト識別子
    request_id: str = "",
    #: 次のページの開始位置
    cursor: str = "",
):
    stmt = period[2].where(condition)
    if request_id:
        stmt = stmt.where(AccessLog.request_id == request_id)
    if cursor:
        try:
            stamp, key = cursor.split("|", 1)
            at = datetime.fromisoformat(stamp)
        except ValueError as exc:
            raise HTTPException(422, "無効なカーソルです") from exc
        stmt = stmt.where(
            AccessLog.at >= at, tuple_(AccessLog.at, AccessLog.request_id) > tuple_(at, key)
        )
    records = list(db.scalars(stmt.order_by(AccessLog.at, AccessLog.request_id).limit(251)))
    headers = {"Content-Disposition": 'attachment; filename="access-log.jsonl"'}
    if len(records) > 250:
        last = records[249]
        headers["X-Next-Cursor"] = last.at.isoformat() + "|" + last.request_id
    return Response(
        "".join(
            json.dumps(exported_invocation(row, log_data(row)), ensure_ascii=False) + "\n"
            for row in records[:250]
        ),
        media_type="application/x-ndjson",
        headers=headers,
    )


#: 閲覧できるアクセスログのAPIと利用プロジェクトを一覧する
@router.get("/access-logs/dimensions", responses={**domain_errors(403), 200: {"model": list[Dimension]}})
def log_dimensions(condition: LogCondition, db: DB):
    return dimension_rows(db, select(AccessLog).where(condition))
