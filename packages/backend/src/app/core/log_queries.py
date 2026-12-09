"""利用統計とアクセス履歴で共通の期間・集計軸を照合する。"""

from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Depends, HTTPException, Query
from sqlalchemy import select
from tsugite_db.models import AccessLog, Asset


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


def dimension_rows(db, stmt):
    stmt = (
        stmt.with_only_columns(AccessLog.asset_id, Asset.name, AccessLog.project)
        .join(Asset, Asset.id == AccessLog.asset_id)
        .distinct()
    )
    return [{"asset_id": r.asset_id, "name": r.name, "project": r.project} for r in db.execute(stmt)]
