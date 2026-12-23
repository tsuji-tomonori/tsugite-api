"""並行公開した二版の契約、移行通知、呼び出しと監査を確認する。"""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from app.apis.consumer import gateway
from app.apis.discover import detail
from app.core import upstream_limits, version_lifecycle
from app.core.auth import DEMO_GROUPS
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse
from tsugite_db.models import Access, AccessLog, Affiliation, Event, Notice
from tsugite_db.session import engine

from tests.support.catalog import FORM, SPEC, approved, headers, invocation_headers, publish_asset
from tests.support.quint import histories


@pytest.fixture
def versions(portal, monkeypatch):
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
    return old, url, legacy, new, next_url, owner, finance, next_reader


def approve_version(portal, url, owner, reader, project, environment="sandbox"):
    grant = (
        portal.post(
            url + "/requests",
            headers=reader,
            json={
                "project": project,
                "environment": environment,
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


def test_version_migration_preserves_isolation(portal, monkeypatch, versions):
    """旧版・新版の利用権と通知宛先を分離し、期限の瞬間から旧版だけの転送を止める。"""
    old, url, legacy, new, next_url, owner, finance, next_reader = versions
    second_project = "supply"
    approve_version(portal, next_url, owner, next_reader, second_project)
    approve_version(portal, url, owner, finance, "finance", "production")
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
    assert portal.get(legacy.replace("sandbox", "production"), headers=finance_auth).json() == {
        "version": 1
    }
    assert (
        portal.get(
            f"/api/invoke/{old}~stock-lookup/sandbox/finance/items", headers=finance_auth
        ).status_code
        == 410
    )
    assert portal.get(newer.replace("finance", second_project), headers=test_auth).json() == {
        "version": 2
    }
    assert sent == ["/items", "/new/items", "/items", "/items", "/new/items"]
    with Session(engine()) as db:
        assert db.scalars(select(Notice.project).where(Notice.title.endswith("の版移行"))).all() == [
            "finance"
        ]
        assert set(db.scalars(select(AccessLog.asset_id).where(AccessLog.status == 200))) == {old, new}
        assert db.scalar(select(Event.detail).where(Event.action == "version.retirement")).startswith(
            new
        )

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "frontend/src/web_app"))
    from content.product_sdk import generate

    sdk = {}
    asset = portal.get(next_url, headers=next_reader).raise_for_status().json()
    exec(compile(generate(asset), "tsugite_client.py", "exec"), sdk)
    assert sdk["API_VERSION"] == "2.0"
    token = test_auth["Authorization"].removeprefix("Bearer ")
    client = sdk["Client"](portal, "sandbox", second_project, token)
    monkeypatch.setattr(upstream_limits, "time_ns", lambda: 100_000_000_000)
    portal.put(
        next_url + "/traffic-limits/sandbox", headers=owner, json={"rate": 1, "burst": 1}
    ).raise_for_status()
    count = len(sent)
    assert sdk["Client"](portal, "production", second_project, token).get_items().status_code == 403
    assert len(sent) == count
    assert client.get_items().json() == {"version": 2}
    denied = portal.get(newer.replace("finance", second_project), headers=test_auth)
    assert denied.status_code == 429 and denied.headers["Retry-After"] == "1", "[version.sdk.quota]"
    assert client.get_items().status_code == 429
    assert portal.get(legacy, headers=finance_auth).status_code == 410
    assert sent[count:] == ["/new/items"]


@pytest.mark.parametrize("states", histories("versionmigration"))
def test_version_trace(portal, monkeypatch, versions, states):
    """版移行モデルの操作をHTTPで再生し、通知、版別利用権、転送、成功記録を各状態に照合する。"""
    old, url, legacy, new, next_url, owner, finance, supply = versions
    readers = {"finance": finance, "supply": supply}
    approve_version(portal, url, owner, finance, "finance", "production")
    approve_version(portal, url, owner, supply, "supply", "production")
    auth = {project: invocation_headers(portal, reader, project) for project, reader in readers.items()}
    asset_ids = {1: old, 2: new}
    anchor = datetime.now(UTC) + timedelta(days=1)
    forwarded = []

    def dispatch(target, method, path, query, body, headers):
        forwarded.append(path)
        return JSONResponse({})

    monkeypatch.setattr(gateway, "dispatch", dispatch)
    previous = states[0]
    successful = []
    for state in states:
        instant = anchor + timedelta(microseconds=state["now"] - 2)
        monkeypatch.setattr(version_lifecycle, "now", lambda: instant)
        for environment, field in (
            ("sandbox", "sandboxDeadline"),
            ("production", "productionDeadline"),
        ):
            if state[field] and not previous[field]:
                revision = portal.get(url, headers=owner).raise_for_status().json()["revision"]
                deadline = anchor + timedelta(microseconds=state[field] - 2)
                portal.put(
                    url + "/version-retirement/" + environment,
                    headers=owner,
                    json={
                        "successor": "stock-v2",
                        "revision": revision,
                        "ends_at": deadline.isoformat(),
                    },
                ).raise_for_status()
        prior_grants = {tuple(pair["#tup"]) for pair in previous["grants"]["#set"]}
        grants = {tuple(pair["#tup"]) for pair in state["grants"]["#set"]}
        for project, version, environment in grants - prior_grants:
            assert version == 2
            approve_version(portal, next_url, owner, readers[project], project, environment)
        step = state["last"]
        if project := step["project"]:
            environment = step["environment"]
            route = {
                0: legacy.replace("/sandbox/", f"/{environment}/"),
                1: f"/api/invoke/{old}~stock-lookup/{environment}/finance/items",
                2: f"/api/invoke/{old}~stock-v2/{environment}/finance/items",
            }[step["requested"]]
            before = len(forwarded)
            response = portal.get(route.replace("/finance/", f"/{project}/"), headers=auth[project])
            assert response.status_code == step["status"]
            expected = {"old": ["/items"], "new": ["/new/items"], "": []}[step["target"]]
            assert forwarded[before:] == expected
            if expected:
                successful.append((project, asset_ids[step["resolved"]], environment))
        with Session(engine()) as db:
            assert set(
                db.execute(
                    select(Access.project, Access.asset_id, Access.environment).where(
                        Access.status == "approved",
                        Access.asset_id.in_((old, new)),
                    )
                )
            ) == {(project, asset_ids[version], environment) for project, version, environment in grants}
            notices = db.execute(
                select(Notice.project, Notice.body).where(Notice.title.endswith("の版移行"))
            )
            assert sorted((project, body.split(" ", 1)[0]) for project, body in notices) == sorted(
                tuple(pair["#tup"]) for pair in state["notified"]["#set"]
            )
            assert sorted(
                db.execute(
                    select(AccessLog.project, AccessLog.asset_id, AccessLog.environment).where(
                        AccessLog.status == 200
                    )
                )
            ) == sorted(successful)
        previous = state


def test_provider_version_status_read_model(portal, monkeypatch, versions):
    """提供者の版・環境に限り、承認済みレコードと期限時点で有効な件数を区別する。"""
    _, url, _, new, _, owner, finance, _ = versions
    approve_version(portal, url, owner, finance, "finance", "production")
    deadline = datetime.now(UTC) + timedelta(days=1)
    revision = portal.get(url, headers=owner).raise_for_status().json()["revision"]
    portal.put(
        url + "/version-retirement/sandbox",
        headers=owner,
        json={"successor": new, "revision": revision, "ends_at": deadline.isoformat()},
    ).raise_for_status()
    monkeypatch.setattr(detail, "now", lambda: deadline - timedelta(microseconds=1))
    before = portal.get(url, headers=owner).raise_for_status().json()["provider_version_status"]
    assert before["sandbox"]["approved_records"] == before["sandbox"]["effective_records"] == 1
    assert before["sandbox"]["successor"] == new and before["sandbox"]["successor_published"] is True
    assert before["sandbox"]["deadline_reached"] is False
    assert "provider_version_status" not in portal.get(url, headers=finance).raise_for_status().json()
    monkeypatch.setattr(detail, "now", lambda: deadline)
    after = portal.get(url, headers=owner).raise_for_status().json()["provider_version_status"]
    assert after["sandbox"]["effective_records"] == 0 and after["sandbox"]["approved_records"] == 1
    assert after["sandbox"]["deadline_reached"] and after["sandbox"]["accepting_requests"]
    assert after["production"]["effective_records"] == 1
    assert not after["production"]["deadline_reached"] and after["production"]["successor"] is None
    monkeypatch.setattr(detail, "now", lambda: deadline - timedelta(microseconds=1))
    portal.put(url + "/publication", headers=owner, params={"published": False}).raise_for_status()
    unlisted = portal.get(url, headers=owner).raise_for_status().json()["provider_version_status"]
    assert not unlisted["sandbox"]["accepting_requests"]
    assert not unlisted["production"]["accepting_requests"]
    assert unlisted["sandbox"]["effective_records"] == 1
    assert unlisted["production"]["effective_records"] == 1


def test_provider_version_status_distinguishes_unknown_from_zero(portal, versions):
    """個人の外部所属が不明なら未確認、確定済みの停止・無効所属・取消なら除外する。"""
    old, url, _, _, _, owner, _, _ = versions
    admin = headers(portal, "admin")
    org = "/api/workspace/units/finance"
    portal.put(
        org,
        headers=admin,
        json={"kind": "project", "name": "会計"},
    ).raise_for_status()
    with Session(engine()) as db:
        db.add(
            Access(
                id="legacy-individual-external-unconfirmed",
                asset_id=old,
                project="finance",
                environment="sandbox",
                subject="synthetic-unconfirmed-person",
                applicant="synthetic-unconfirmed-person",
                reason="独立した合成利用権",
                status="approved",
            )
        )
        db.commit()

    def sandbox():
        return (
            portal.get(url, headers=owner)
            .raise_for_status()
            .json()["provider_version_status"]["sandbox"]
        )

    assert sandbox()["approved_records"] == 2
    assert sandbox()["effective_records"] is None
    with Session(engine()) as db:
        db.add(
            Affiliation(
                subject="synthetic-unconfirmed-person",
                unit_id="finance",
                active=False,
                leader=False,
                title="",
            )
        )
        db.commit()
    assert sandbox()["approved_records"] == 2 and sandbox()["effective_records"] == 1
    portal.put(
        org + "/state", headers=admin, json={"stopped": True, "stop_reason": "合成試験"}
    ).raise_for_status()
    assert sandbox()["approved_records"] == 2 and sandbox()["effective_records"] == 0
