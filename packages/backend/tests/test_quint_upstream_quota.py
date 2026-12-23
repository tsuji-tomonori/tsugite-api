"""Quintの共有送信枠と実際の転送・通知・DB予約を照合する。"""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest
from app.apis.consumer import gateway
from app.core import upstream_limits
from app.core.workspace import private_project
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session
from starlette.responses import Response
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
    assert portal.put(endpoint + "/staging", headers=owner, json=config).status_code == 409
    assert portal.get(endpoint, headers=owner).json() == {}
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
    admin = headers(portal, "admin")
    project = "other-quota-team"
    portal.put(
        f"/api/workspace/units/{project}",
        headers=admin,
        json={"name": "別の利用チーム", "kind": "project"},
    ).raise_for_status()
    portal.put(
        "/api/workspace/memberships", headers=admin, json={"subject": "consumer", "unit_id": project}
    ).raise_for_status()
    right = (
        portal.post(
            url + "/requests",
            headers=user,
            json={"project": project, "environment": "sandbox", "reason": "別の利用チームで確認"},
        )
        .raise_for_status()
        .json()
    )
    portal.post(
        "/api/requests/" + right["id"],
        headers=owner,
        json={"action": "approve", "revision": right["revision"], "reason": "確認"},
    ).raise_for_status()
    other_token = invocation_headers(portal, user, project)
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

    def detail(response, *, audit=False):
        params = {"request_id": response.headers["X-Request-ID"]}
        if audit:
            params["scope"] = "audit"
        return (
            portal.get("/api/access-logs/detail", headers=admin if audit else user, params=params)
            .raise_for_status()
            .json()
        )

    def same_public_history(response, *, forwarded=False):
        own = detail(response)
        audited = detail(response, audit=True)
        expected = {**own, "error_code": "http_429"}
        if forwarded:
            approvals = (
                portal.get("/api/audit", params={"asset_id": asset, "action": "approve"}, headers=admin)
                .raise_for_status()
                .json()
            )
            [finance_approval] = [event for event in approvals if event["project"] == "finance"]
            expected.update(
                spec_release_number=1,
                spec_api_version="1.0",
                approval_basis="manual",
                approval_request_id=finance_approval["request_id"],
            )
        assert audited == expected, "[audit-429-projection]"
        exports = []
        for caller, scope in ((user, "personal"), (admin, "audit")):
            data = (
                portal.get(
                    "/api/access-logs/download",
                    headers=caller,
                    params={"request_id": own["request_id"], "scope": scope},
                )
                .raise_for_status()
                .text
            )
            record = json.loads(data)
            assert record["request_id"] == own["request_id"] and record["status"] == 429
            assert record["reason"] == "http_429" and "limit_kind" not in record, (
                "[export-429-projection]"
            )
            exports.append(record)
        assert exports[0] == exports[1]

    assert portal.get(path, headers=token).status_code == 200
    shared = portal.get(path, headers=token)
    assert shared.status_code == 429 and shared.headers["Retry-After"] == "1"
    assert shared.json()["detail"] == "この環境への呼び出しが集中しています"
    assert detail(shared)["error_code"] == "product_environment_shared_limit", "[shared-limit-reason]"
    same_public_history(shared)
    other = portal.get(f"/api/invoke/{asset}/sandbox/{project}/items", headers=other_token)
    assert other.status_code == 429 and detail(other)["project"] == project
    assert detail(other)["error_code"] == "product_environment_shared_limit"
    assert portal.get("/api/alerts", headers=owner).json()[0]["calls"] == 1
    now += 1
    assert portal.get(path, headers=token).status_code == 200
    now += 1
    project = portal.get(path, headers=token)
    assert project.status_code == 429 and "Retry-After" not in project.headers
    assert project.json()["detail"] == "この期間の利用上限に達しました"
    assert detail(project)["error_code"] == "project_period_limit", "[project-limit-reason]"
    same_public_history(project)
    portal.put("/api/alerts", headers=owner, json={**rule, "enabled": False}).raise_for_status()
    assert portal.get(path, headers=token).status_code == 200
    assert dispatch.call_count == 3

    now += 1
    upstream = Mock(return_value=Response("上流の429", status_code=429, headers={"Retry-After": "20"}))
    monkeypatch.setattr(gateway, "dispatch", upstream)
    forwarded = portal.get(path, headers=token)
    assert forwarded.status_code == 429 and forwarded.headers["Retry-After"] == "20"
    assert forwarded.text == "上流の429" and upstream.call_count == 1
    assert detail(forwarded)["error_code"] == "http_429"
    same_public_history(forwarded, forwarded=True)


@pytest.mark.parametrize(
    ("reason", "failures", "status", "attempts"),
    [
        pytest.param(
            "40001",
            1,
            200,
            2,
            id="recovered",
            marks=pytest.mark.case_detail("最初の競合だけを再試行する"),
        ),
        pytest.param(
            "OC000",
            4,
            429,
            4,
            id="exhausted",
            marks=pytest.mark.case_detail("再試行を使い切った場合は転送しない"),
        ),
        pytest.param(
            "08006",
            1,
            502,
            1,
            id="disconnected",
            marks=pytest.mark.case_detail("接続エラーを再試行可能な競合として扱わない"),
        ),
    ],
)
def test_reservation_retry_preserves_limits(portal, monkeypatch, reason, failures, status, attempts):
    """DB予約の競合や切断で分単位枠と通知を重複させず、コミット後に一度だけ転送する。"""
    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    key, _, path = approved(portal, owner, user)
    token = invocation_headers(portal, user)
    rule = {
        "asset_id": key,
        "project": "finance",
        "environment": "sandbox",
        "minutes": 1440,
        "threshold": 1,
        "stop": True,
    }
    portal.put("/api/alerts", headers=owner, json=rule).raise_for_status()
    previous = portal.get("/api/notifications/count", headers=user).json()["unread"]
    dispatch = Mock(wraps=gateway.dispatch)
    monkeypatch.setattr(gateway, "dispatch", dispatch)

    class ReservationError(Exception):
        sqlstate = reason

    reserve = Mock(side_effect=[OperationalError("予約", {}, ReservationError())] * failures + [None])
    monkeypatch.setattr(gateway, "reserve_upstream", reserve)
    response = portal.get(path, headers=token)
    assert response.status_code == status
    assert reserve.call_count == attempts
    if status == 429:
        assert response.headers["Retry-After"] == "1"
        detail = (
            portal.get(
                "/api/access-logs/detail",
                headers=user,
                params={"request_id": response.headers["X-Request-ID"]},
            )
            .raise_for_status()
            .json()
        )
        assert detail["error_code"] == "http_429"
    committed = int(status == 200)
    assert dispatch.call_count == committed
    assert portal.get("/api/alerts", headers=owner).json()[0]["calls"] == committed
    assert portal.get("/api/notifications/count", headers=user).json()["unread"] == previous + committed
