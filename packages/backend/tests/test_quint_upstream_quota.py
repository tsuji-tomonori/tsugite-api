"""Quintの共有送信枠と実際の転送・通知・DB予約を照合する。"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest
from app.apis.consumer import gateway
from app.core import upstream_limits
from app.core.workspace import private_project
from fastapi import HTTPException
from sqlalchemy.orm import Session
from tsugite_db.models import UpstreamLimit
from tsugite_db.session import engine

from tests.support.catalog import approved, headers, invocation_headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("upstreamquota"))
def test_shared_traffic_history(states, portal, monkeypatch):
    """2プロジェクトの転送件数と再試行時期を照合し、拒否時に上流へ送らない。"""
    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    key, url, path = approved(portal, owner, user)
    personal = private_project("consumer")
    row = (
        portal.post(
            url + "/requests",
            headers=user,
            json={
                "project": personal,
                "environment": "sandbox",
                "personal": True,
                "reason": "個人の検証",
            },
        )
        .raise_for_status()
        .json()
    )
    portal.post(
        "/api/requests/" + row["id"],
        headers=owner,
        json={"action": "approve", "revision": row["revision"], "reason": "確認"},
    ).raise_for_status()
    tokens = {
        "finance": invocation_headers(portal, user),
        "personal": invocation_headers(portal, user, personal),
    }
    endpoint = url + "/traffic-limits"
    config = {"rate": 1, "burst": 2}
    assert portal.put(endpoint + "/sandbox", headers=user, json=config).status_code == 403
    portal.put(endpoint + "/sandbox", headers=owner, json=config).raise_for_status()
    assert portal.get(endpoint, headers=owner).raise_for_status().json() == {"sandbox": config}
    dispatch = Mock(wraps=gateway.dispatch)
    monkeypatch.setattr(gateway, "dispatch", dispatch)
    now = 100
    monkeypatch.setattr(upstream_limits, "time_ns", lambda: now * 1_000_000_000)
    for step in states:
        now = 100 + step["now"]
        if step["operation"] == "invoke":
            group = step["project"]
            response = portal.get(
                path if group == "finance" else path.replace("/finance/", "/" + personal + "/"),
                headers=tokens[group],
            )
            assert response.status_code == step["response"], response.text
            if response.status_code == 429:
                assert response.headers["Retry-After"] == "1"
        assert dispatch.call_count == step["forwarded"]
    portal.put(endpoint + "/sandbox", headers=owner, json={"rate": 2, "burst": 4}).raise_for_status()
    portal.put(endpoint + "/sandbox", headers=owner).raise_for_status()
    assert portal.get(endpoint, headers=owner).json() == {}
    assert portal.get(path, headers=tokens["finance"]).status_code == 200


def test_atomic_traffic_reservations(portal, monkeypatch):
    """独立したDB接続が同時予約しても同じ環境は2件だけ通り、別環境の枠は消費しない。"""
    monkeypatch.setattr(upstream_limits, "time_ns", lambda: 1_000_000_000)
    database = engine()
    with Session(database) as db:
        for env in ("sandbox", "production"):
            db.add(UpstreamLimit(asset_id="asset", environment=env, rate=1, burst=2, scheduled_us=0))
        db.commit()
    ready = Barrier(6)

    def attempt(_):
        with Session(database) as db:
            ready.wait(timeout=10)
            try:
                upstream_limits.reserve_upstream(db, "asset", "sandbox")
                db.commit()
                return 200
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=6) as pool:
        assert sorted(pool.map(attempt, range(6))) == [200, 200, 429, 429, 429, 429]
    with Session(database) as db:
        upstream_limits.reserve_upstream(db, "asset", "production")
        db.commit()


def test_project_and_shared_limits_reserve_together(portal, monkeypatch):
    """共有枠で拒否した件は分単位枠を使わず、分単位枠で拒否した件も共有枠を使わない。"""
    from app.apis.organization import alerts

    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    asset, url, path = approved(portal, owner, user)
    token = invocation_headers(portal, user)
    now = 120
    monkeypatch.setattr(alerts, "time", lambda: now)
    monkeypatch.setattr(upstream_limits, "time_ns", lambda: now * 1_000_000_000)
    dispatch = Mock(wraps=gateway.dispatch)
    monkeypatch.setattr(gateway, "dispatch", dispatch)
    portal.put(
        url + "/traffic-limits/sandbox", headers=owner, json={"rate": 1, "burst": 1}
    ).raise_for_status()
    rule = {
        "asset_id": asset,
        "project": "finance",
        "environment": "sandbox",
        "minutes": 1,
        "stop": True,
        "threshold": 2,
    }
    portal.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    assert portal.get(path, headers=token).status_code == 200
    assert portal.get(path, headers=token).status_code == 429
    assert portal.get("/api/alerts", headers=owner).json()[0]["calls"] == 1
    now += 1
    assert portal.get(path, headers=token).status_code == 200
    now += 1
    assert portal.get(path, headers=token).status_code == 429
    portal.put("/api/alerts", headers=owner, json={**rule, "enabled": False}).raise_for_status()
    assert portal.get(path, headers=token).status_code == 200
    assert dispatch.call_count == 3
