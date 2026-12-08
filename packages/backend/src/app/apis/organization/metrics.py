"""組織の利用統計と監視対象を取得する。"""

from calendar import monthrange
from datetime import UTC, datetime, timedelta
from typing import Literal

from app.apis.organization.directory import visible
from app.core.log_queries import Range, dimension_rows
from app.core.monthly_latency import percentile
from app.core.workspace import project_label, units
from app.dependencies import DB, User
from app.outputs.observability import Dimension, ManagementTarget, Metrics, MonthlyLatency
from app.schemas.catalog.fields import Env
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import Integer, case, cast, extract, func, select
from tsugite_db.models import Access, AccessLog, Asset

router = APIRouter()


#: 時間帯別の呼び出し件数と応答時間を集計する
@router.get("/metrics", responses={**domain_errors(403), 200: {"model": Metrics}})
def metrics(
    actor: User,
    db: DB,
    period: Range,
    #: 集計間隔（分）
    minutes: Literal["1", "5", "15", "60", "1440"] = "60",
    #: 集計対象の部署・プロジェクト識別子
    unit: str = "",
):
    start, end, stmt = period
    seconds = int(minutes) * 60
    width = timedelta(seconds=seconds)
    origin = datetime(1970, 1, 1, tzinfo=UTC)
    first = (start - origin) // width
    last = (end - origin - timedelta(microseconds=1)) // width
    if last - first > 1500:
        raise HTTPException(422, "期間を短くするか集計間隔を長くしてください")
    buckets: list[dict] = [
        dict(
            at=datetime.fromtimestamp(n * seconds, UTC).isoformat(),
            calls=0,
            success=0,
            errors=0,
            denied=0,
            avg_ms=0,
            max_ms=0,
        )
        for n in range(first, last + 1)
    ]
    if db.get_bind().dialect.name == "sqlite":
        # SQLiteの日時関数が小数秒を次の秒に丸める前に切り捨てる。
        epoch = cast(func.strftime("%s", func.substr(AccessLog.at, 1, 19)), Integer)
    else:
        epoch = extract("epoch", AccessLog.at)
    bucket_id = func.floor(epoch / seconds).label("bucket_id")
    status = AccessLog.status
    grouped = (
        visible(stmt, actor, db, unit)
        .with_only_columns(
            bucket_id,
            func.count().label("calls"),
            func.sum(case((status.between(200, 299), 1), else_=0)).label("success"),
            func.sum(case((status >= 400, 1), else_=0)).label("errors"),
            func.sum(case((status.in_((401, 403, 429)), 1), else_=0)).label("denied"),
            func.sum(AccessLog.duration_ms).label("elapsed"),
            func.max(AccessLog.duration_ms).label("maximum"),
        )
        .group_by("bucket_id")
    )
    for row in db.execute(grouped):
        buckets[int(row.bucket_id) - first].update(
            calls=row.calls,
            success=row.success,
            errors=row.errors,
            denied=row.denied,
            avg_ms=round(row.elapsed / row.calls, 1),
            max_ms=row.maximum,
        )
    return {"start": start, "end": end, "minutes": int(minutes), "points": buckets}


#: 監視対象に指定できるAPIの利用先を一覧する
@router.get("/management-targets", responses={200: {"model": list[ManagementTarget]}})
def management_targets(actor: User, db: DB):
    stmt = (
        select(Access, Asset.name)
        .join(Asset, Asset.id == Access.asset_id)
        .where(Asset.removed_at.is_(None))
    )
    if not actor.admin:
        stmt = stmt.where(Asset.owner.in_(actor.owners))
    tree = units(db)
    return [
        {
            "id": "/".join((r.asset_id, r.project, r.environment)),
            "asset_id": r.asset_id,
            "name": name,
            "project": r.project,
            "project_label": project_label(tree, r.project),
            "environment": r.environment,
        }
        for r, name in db.execute(stmt.order_by(Asset.name, Access.project, Access.environment))
    ]


#: 利用統計を絞り込めるAPIとプロジェクトを一覧する
@router.get("/metric-dimensions", responses={**domain_errors(403), 200: {"model": list[Dimension]}})
def dimensions(
    actor: User,
    db: DB,
    #: 集計対象の部署・プロジェクト識別子
    unit: str = "",
):
    return dimension_rows(db, visible(select(AccessLog), actor, db, unit))


#: 環境別の月間p95応答時間と呼び出し件数を取得する
@router.get(
    "/metrics/monthly",
    operation_id="monthlyLatency",
    responses={**domain_errors(403), 200: {"model": MonthlyLatency}},
)
def monthly_latency(
    actor: User,
    db: DB,
    #: 対象の提供環境
    environment: Env,
    #: UTCの対象年月
    month: str = Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
    #: 集計対象の部署・プロジェクト識別子
    unit: str = "",
):
    try:
        start = datetime.fromisoformat(month + "-01").replace(tzinfo=UTC)
        end = start + timedelta(days=monthrange(start.year, start.month)[1])
    except (ValueError, OverflowError) as exc:
        raise HTTPException(422, "対象年月を指定してください") from exc
    stmt = select(AccessLog).where(
        AccessLog.at >= start, AccessLog.at < end, AccessLog.environment == environment
    )
    return {"month": month, "environment": environment, **percentile(db, visible(stmt, actor, db, unit))}
