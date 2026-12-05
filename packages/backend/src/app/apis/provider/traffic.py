"""提供者が環境別の共有送信枠を設定する。"""

from app.core.catalog import event, record
from app.core.diagnostics import asset_object
from app.dependencies import DB, User
from app.schemas.alerts import TrafficLimit
from app.schemas.catalog.fields import Env
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from tsugite_db.models import UpstreamLimit

router = APIRouter()


#: 商品に設定された環境別の共有送信枠を取得する
@router.get(
    "/apis/{key}/traffic-limits", operation_id="trafficLimits", response_model=dict[str, TrafficLimit]
)
def limits(
    #: 商品識別子
    key: str,
    db: DB,
):
    record(db, key)
    return {
        r.environment: TrafficLimit(rate=r.rate, burst=r.burst)
        for r in db.scalars(select(UpstreamLimit).where(UpstreamLimit.asset_id == key))
    }


#: 商品の環境別の共有送信枠を設定または解除する
@router.put(
    "/apis/{key}/traffic-limits/{environment}",
    operation_id="configureTrafficLimit",
    responses=domain_errors(409),
    response_model=TrafficLimit | None,
)
def configure_limit(
    #: 商品識別子
    key: str,
    #: 送信枠を設定する提供環境
    environment: Env,
    db: DB,
    request: Request,
    actor: User,
    data: TrafficLimit | None = None,
):
    asset = record(db, key)
    if environment not in asset_object(asset, "targets"):
        raise HTTPException(409, "商品に設定された環境を選んでください")
    row = db.get(UpstreamLimit, (key, environment))
    if data is None:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(
            UpstreamLimit(
                asset_id=key, environment=environment, rate=data.rate, burst=data.burst, scheduled_us=0
            )
        )
    else:
        row.rate, row.burst = data.rate, data.burst
    event(
        db,
        request,
        actor,
        asset,
        "traffic.configure",
        environment=environment,
        detail=f"{data.rate}件/秒・集中{data.burst}件" if data else "解除",
    )
    db.commit()
    return data
