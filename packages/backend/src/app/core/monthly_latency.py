"""閲覧可能な呼び出し全体から月間の最近順位法によるp95を求める。"""

from sqlalchemy import func, select
from tsugite_db.models import AccessLog


def percentile(db, visible_logs):
    frequencies = (
        visible_logs.with_only_columns(AccessLog.duration_ms, func.count().label("n"))
        .group_by(AccessLog.duration_ms)
        .subquery()
    )
    ranks = select(
        frequencies.c.duration_ms,
        func.sum(frequencies.c.n).over(order_by=frequencies.c.duration_ms).label("cumulative"),
        func.sum(frequencies.c.n).over().label("total"),
    ).subquery()
    row = db.execute(
        select(ranks.c.duration_ms, ranks.c.total)
        .where(ranks.c.cumulative * 100 >= ranks.c.total * 95)
        .order_by(ranks.c.duration_ms)
        .limit(1)
    ).first()
    return {"calls": int(row.total), "p95_ms": row.duration_ms} if row else {"calls": 0, "p95_ms": None}
