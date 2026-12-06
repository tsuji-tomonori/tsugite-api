"""並行公開した二版の契約、移行通知、呼び出しと監査を確認する。"""

from datetime import UTC, datetime, timedelta

from app.apis.consumer import gateway
from app.core import version_lifecycle
from app.core.auth import DEMO_GROUPS
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse
from tsugite_db.models import AccessLog, Event, Notice
from tsugite_db.session import engine

from tests.support.catalog import FORM, SPEC, approved, headers, invocation_headers, publish_asset


def test_version_migration_preserves_isolation(portal, monkeypatch):
    """旧版・新版の利用権と通知宛先を分離し、期限の瞬間から旧版だけの転送を止める。"""
    owner, finance = headers(portal, "provider"), headers(portal, "consumer")
    old, url, legacy = approved(portal, owner, finance)
    new = (
        portal.post(
            "/api/apis",
            headers=owner,
            json={
                **FORM,
                "slug": "stock-v2",
                "version_of": old,
                "base_path": "/new",
                "name": "在庫・新版",
                "spec": {**SPEC, "info": {**SPEC["info"], "version": "2.0"}},
            },
        )
        .raise_for_status()
        .json()["id"]
    )
    next_url = "/api/apis/" + new
    publish_asset(portal, next_url, owner).raise_for_status()
    monkeypatch.setitem(DEMO_GROUPS, "next-reader", ["use-supply"])
    next_reader = headers(portal, "next-reader")
    second_project = "supply"
    grant = (
        portal.post(
            next_url + "/requests",
            headers=next_reader,
            json={
                "project": second_project,
                "environment": "sandbox",
                "reason": "新版の検証",
                "personal": False,
            },
        )
        .raise_for_status()
        .json()
    )
    if grant["status"] == "pending":
        portal.post(
            "/api/requests/" + grant["id"],
            headers=owner,
            json={"action": "approve", "revision": grant["revision"], "reason": "検証を承認"},
        ).raise_for_status()
    finance_auth, test_auth = (
        invocation_headers(portal, finance),
        invocation_headers(portal, next_reader, second_project),
    )
    sent = []

    def dispatch(target, method, path, query, body, headers):
        sent.append(path)
        return JSONResponse({"version": 2 if path.startswith("/new/") else 1})

    monkeypatch.setattr(gateway, "dispatch", dispatch)
    newer = f"/api/invoke/{old}~stock-v2/sandbox/finance/items"
    assert portal.get(legacy, headers=finance_auth).json() == {"version": 1}
    assert portal.get(newer, headers=finance_auth).status_code == 403
    assert portal.get(newer.replace("finance", second_project), headers=test_auth).json() == {
        "version": 2
    }
    assert portal.get(legacy.replace("finance", second_project), headers=test_auth).status_code == 403
    old_row = portal.get(url, headers=owner).raise_for_status().json()
    deadline = datetime.now(UTC) + timedelta(days=1)
    change = {"successor": "stock-v2", "revision": old_row["revision"], "ends_at": deadline.isoformat()}
    schedule = url + "/version-retirement/sandbox"
    assert portal.put(schedule, headers=finance, json=change).status_code == 403
    assert (
        portal.put(schedule, headers=owner, json={**change, "successor": "unknown"}).status_code == 404
    )
    assert portal.put(schedule, headers=owner, json={**change, "ends_at": "tomorrow"}).status_code == 422
    for invalid in (
        {**change, "successor": old},
        {**change, "revision": old_row["revision"] + 1},
        {**change, "ends_at": (datetime.now(UTC) - timedelta(seconds=1)).isoformat()},
    ):
        assert portal.put(schedule, headers=owner, json=invalid).status_code == 409
    assert portal.get(newer.replace(old + "~", new + "~"), headers=finance_auth).status_code == 404
    portal.put(schedule, headers=owner, json=change).raise_for_status()
    assert portal.put(schedule, headers=owner, json=change).status_code == 409
    assert portal.get(url, headers=finance).json()["retirements"]["sandbox"]["successor"] == new
    assert portal.get(newer, headers=finance_auth).status_code == 403
    monkeypatch.setattr(version_lifecycle, "now", lambda: deadline - timedelta(microseconds=1))
    assert portal.get(legacy, headers=finance_auth).json() == {"version": 1}
    monkeypatch.setattr(version_lifecycle, "now", lambda: deadline)
    assert portal.get(legacy, headers=finance_auth).status_code == 410
    assert (
        portal.get(
            f"/api/invoke/{old}~stock-lookup/sandbox/finance/items", headers=finance_auth
        ).status_code
        == 410
    )
    assert portal.get(newer.replace("finance", second_project), headers=test_auth).json() == {
        "version": 2
    }
    assert sent == ["/items", "/new/items", "/items", "/new/items"]
    with Session(engine()) as db:
        assert db.scalars(select(Notice.project).where(Notice.title.endswith("の版移行"))).all() == [
            "finance"
        ]
        assert set(db.scalars(select(AccessLog.asset_id).where(AccessLog.status == 200))) == {old, new}
        assert db.scalar(select(Event.detail).where(Event.action == "version.retirement")).startswith(
            new
        )
