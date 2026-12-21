"""確定停止の理由を、既存の対象別管理・監査の範囲だけで読み取る。"""

from app.apis.organization.directory import manages
from app.core.workspace import units
from app.dependencies import DB, User
from app.schemas.errors import domain_errors
from app.schemas.stop_reasons import StopReasonReading, StopTarget
from fastapi import APIRouter, HTTPException
from sqlalchemy import and_, select
from tsugite_db.models import Event, StopReason

router = APIRouter()


#: 対象を管理・監査できる場合に限り、確定済みの停止理由を確認する
@router.get("/audit/stop-reason", responses={**domain_errors(403), 200: {"model": StopReasonReading}})
def stop_reason(
    actor: User,
    db: DB,
    #: 停止対象の区別
    kind: StopTarget,
    #: 停止したAPI版または部署・プロジェクトの識別子
    key: str,
    #: 照合する停止イベントのリクエスト識別子。省略した場合はその対象の直近の停止
    request_id: str = "",
):
    if not (actor.admin or actor.auditor or (kind == "unit" and manages(actor, units(db), key))):
        raise HTTPException(403, "この対象の停止理由を閲覧する権限がありません")
    asset = kind == "asset"
    query = (
        select(StopReason.reason)
        .select_from(Event)
        .outerjoin(
            StopReason,
            and_(
                Event.request_id == StopReason.request_id,
                StopReason.kind == kind,
                StopReason.target == key,
            ),
        )
        .where(
            Event.action == ("invoke.suspend" if asset else "unit.stop"),
            (Event.asset_id if asset else Event.project) == key,
        )
    )
    if request_id:
        query = query.where(Event.request_id == request_id)
    # 古いアプリの停止や組織の同状態再送には理由がない。前回の理由へは戻らない。
    return {"stop_reason": db.scalar(query.order_by(Event.at.desc(), Event.id.desc()).limit(1))}
