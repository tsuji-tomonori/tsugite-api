"""商品・環境ごとの共有送信枠を転送の前に予約する。"""

from time import time_ns

from app.core.diagnostics import UsageLimitExceeded
from sqlalchemy import case, select, update
from tsugite_db.models import UpstreamLimit

SECOND = 1_000_000


def reserve_upstream(db, asset_id, environment):
    rule = db.get(UpstreamLimit, (asset_id, environment))
    if rule is None:
        return
    now = time_ns() // 1000
    spacing = (SECOND + rule.rate - 1) // rule.rate
    latest = now + (rule.burst - 1) * spacing
    reserved = db.scalar(
        update(UpstreamLimit)
        .where(
            UpstreamLimit.asset_id == asset_id,
            UpstreamLimit.environment == environment,
            UpstreamLimit.rate == rule.rate,
            UpstreamLimit.burst == rule.burst,
            UpstreamLimit.scheduled_us <= latest,
        )
        .values(
            scheduled_us=case((UpstreamLimit.scheduled_us < now, now), else_=UpstreamLimit.scheduled_us)
            + spacing
        )
        .returning(UpstreamLimit.scheduled_us)
        .execution_options(synchronize_session=False)
    )
    if reserved is None:
        scheduled = db.scalar(
            select(UpstreamLimit.scheduled_us).where(
                UpstreamLimit.asset_id == asset_id, UpstreamLimit.environment == environment
            )
        )
        if scheduled is None:
            return
        wait = max(1, (scheduled - latest + SECOND - 1) // SECOND)
        raise UsageLimitExceeded(
            "product_environment_shared_limit",
            "この環境への呼び出しが集中しています",
            headers={"Retry-After": str(wait)},
        )
