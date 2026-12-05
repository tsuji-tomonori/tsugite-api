"""環境別の月間p95を実際の集計APIと閲覧権限で検証する。"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import insert
from sqlalchemy.orm import Session
from tsugite_db.models import AccessLog
from tsugite_db.session import engine

from tests.support.catalog import headers


def test_monthly_latency(portal):
    """月境界・環境・権限で分離し、偏った2万件を日別平均にせず母数とp95を返す。"""
    admin, consumer = headers(portal, "admin"), headers(portal, "consumer")
    first = datetime(2026, 12, 1, tzinfo=UTC)
    last = datetime(2027, 1, 1, tzinfo=UTC)
    template = dict(
        actor="consumer",
        owner="supply",
        project="finance",
        asset_id="stock",
        environment="production",
        method="GET",
        operation="/stock",
        status=200,
    )
    with Session(engine()) as db:
        db.execute(
            insert(AccessLog),
            [
                {
                    **template,
                    "request_id": str(i),
                    "duration_ms": 5 if i < 19000 else 700,
                    "at": first if i < 19000 else last - timedelta(microseconds=1),
                }
                for i in range(20000)
            ],
        )
        for n, extra in enumerate(
            [
                {"at": first - timedelta(microseconds=1)},
                {"at": last},
                {"at": first, "environment": "sandbox"},
                {"at": first, "project": "other", "status": 429},
            ]
        ):
            db.add(AccessLog(**{**template, **extra, "request_id": f"other-{n}", "duration_ms": 900}))
        db.commit()
    path = "/api/metrics/monthly"

    def measured(actor, environment):
        result = (
            portal.get(path, params={"month": "2026-12", "environment": environment}, headers=actor)
            .raise_for_status()
            .json()
        )
        return result["calls"], result["p95_ms"]

    assert measured(consumer, "production") == (20000, 5)
    assert measured(admin, "production") == (20001, 700)
    assert measured(consumer, "sandbox") == (1, 900)
    assert measured(admin, "staging") == (0, None)
    assert (
        portal.get(
            path,
            headers=consumer,
            params={"month": "2026-12", "environment": "production", "unit": "other"},
        ).status_code
        == 403
    )
    assert (
        portal.get(
            path, headers=consumer, params={"month": "2026-13", "environment": "production"}
        ).status_code
        == 422
    )
