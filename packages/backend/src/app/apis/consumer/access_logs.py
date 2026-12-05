"""利用者の呼び出し履歴を検索して出力する。"""

import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal

from app.apis.organization.directory import manages, unit_condition
from app.core.diagnostics import exported_invocation
from app.core.log_visibility import led_calls
from app.core.pagination import history_page
from app.core.workspace import private_project, units
from app.dependencies import DB, User
from app.outputs.observability import AccessLog as AccessLogOutput
from app.outputs.observability import AccessLogDetail, Dimension
from app.schemas.errors import domain_errors
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import or_, select, true, tuple_
from sqlalchemy.sql.elements import ColumnElement
from tsugite_db.models import AccessLog, Asset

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


def visible(stmt, actor, db=None, unit=""):
    if unit:
        tree = units(db)
        if not manages(actor, tree, unit):
            raise HTTPException(403, "担当範囲のリーダー権限が必要です")
        return stmt.where(unit_condition(tree, unit))
    if actor.admin or actor.auditor:
        return stmt
    return stmt.where(
        or_(
            AccessLog.owner.in_(actor.owners),
            AccessLog.project.in_(actor.projects | {private_project(actor.subject)}),
        )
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


def interval(
    #: 集計開始日時
    start: datetime | None = None,
    #: 集計終了日時
    end: datetime | None = None,
    #: 対象APIの識別子
    asset_id: str = "",
    #: 利用プロジェクトの識別子
    project: str = "",
    #: 提供環境
    environment: str = "",
    #: 検索するHTTPステータスコード
    status: int = Query(0, ge=0, le=599),
):
    end = end or datetime.now(UTC)
    start = start or end - timedelta(hours=24)
    if not start.tzinfo or not end.tzinfo or not timedelta(0) < end - start <= timedelta(days=31):
        raise HTTPException(422, "タイムゾーン付きで31日以内の期間を指定してください")
    start, end = start.astimezone(UTC), end.astimezone(UTC)
    stm = select(AccessLog).where(AccessLog.at >= start, AccessLog.at < end)
    for column, value in (
        (AccessLog.asset_id, asset_id),
        (AccessLog.project, project),
        (AccessLog.environment, environment),
        (AccessLog.status, status),
    ):
        if value:
            stm = stm.where(column == value)
    return start, end, stm


Range = Annotated[tuple, Depends(interval)]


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
    condition: LogCondition,
    db: DB,
    #: リクエスト識別子
    request_id: str,
):
    stmt = select(AccessLog).where(condition)
    row = db.scalar(stmt.where(AccessLog.request_id == request_id))
    if row is None:
        raise HTTPException(404, "アクセスログが見つかりません")
    data = log_data(row)
    record = exported_invocation(row, data)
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


def dimension_rows(db, stmt):
    stmt = (
        stmt.with_only_columns(AccessLog.asset_id, Asset.name, AccessLog.project)
        .join(Asset, Asset.id == AccessLog.asset_id)
        .distinct()
    )
    return [{"asset_id": r.asset_id, "name": r.name, "project": r.project} for r in db.execute(stmt)]


#: 閲覧できるアクセスログのAPIと利用プロジェクトを一覧する
@router.get("/access-logs/dimensions", responses={**domain_errors(403), 200: {"model": list[Dimension]}})
def log_dimensions(condition: LogCondition, db: DB):
    return dimension_rows(db, select(AccessLog).where(condition))
