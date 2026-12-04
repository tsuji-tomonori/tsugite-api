"""提供者とリーダーの管理範囲を一覧・取消・監査で照合する。"""

from unittest.mock import Mock

import pytest
from botocore.exceptions import BotoCoreError
from sqlalchemy import select
from sqlalchemy.orm import Session
from tsugite_db.models import Event
from tsugite_db.session import engine

from packages.backend.tests.test_org_access import setup_people
from packages.backend.tests.test_quint_grants import publish
from tests.support.catalog import headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("grantmanagement"))
def test_managed_grants(states, portal, monkeypatch):
    """提供者・部署長・プロジェクト長だけが担当する利用権を一覧から取り消せる。"""
    admin, people = setup_people(portal, monkeypatch)
    owner = headers(portal, "provider")
    applicant = people["applicant"]
    for subject, unit, leader in (("approver", "field", False), ("neighbor", "field", True)):
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": unit, "leader": leader},
        ).raise_for_status()
    actors = {
        "provider": owner,
        "member": applicant,
        "departmentLeader": people["approver"],
        "projectLeader": people["neighbor"],
    }
    _, url = publish(portal, owner)
    for state in states:
        target = state["target"]
        user = people["title-user"] if target == "outside" else applicant
        project = (
            portal.get("/api/me", headers=user).json()["personal_project"]
            if target in ("private", "outside")
            else "field"
        )
        grant = (
            portal.post(
                url + "/requests",
                headers=user,
                json={
                    "reason": "検証",
                    "environment": "sandbox",
                    "project": project,
                    "personal": target != "shared",
                },
            )
            .raise_for_status()
            .json()
        )
        path = "/api/requests/" + grant["id"]
        actor = actors[state["role"]]

        def listed():
            return {
                r["id"]: r
                for r in portal.get("/api/managed-grants", headers=actor).raise_for_status().json()
            }

        assert grant["id"] not in listed()
        decision = {"reason": "利用目的を確認", "revision": grant["revision"], "action": "approve"}
        approved = portal.post(path, headers=owner, json=decision).raise_for_status().json()
        rows = listed()
        assert (grant["id"] in rows) == state["visible"]
        if state["visible"]:
            assert rows[grant["id"]]["subject"] == grant["subject"]
        revoke = {"action": "revoke", "reason": "利用終了", "revision": approved["revision"]}
        result = portal.post(path, headers=actor, json=revoke)
        assert result.status_code == state["response"], result.text
        if state["visible"]:
            assert result.json()["status"] == "revoked"
            assert grant["id"] not in listed()
            with Session(engine()) as db:
                audit = db.scalar(
                    select(Event).where(Event.action == "revoke").order_by(Event.at.desc())
                )
                assert (audit.actor, audit.target_subject, audit.detail) == (
                    portal.get("/api/me", headers=actor).json()["subject"],
                    grant["applicant"],
                    "利用終了",
                )
            assert portal.post(path, headers=actor, json=revoke).status_code == 409
        else:
            portal.post(path, headers=owner, json=revoke).raise_for_status()


def test_membership_removed_after_listing(portal, monkeypatch):
    """一覧の表示後に個人の所属が解除された場合、以前の行を使った取消を拒否する。"""
    admin, people = setup_people(portal, monkeypatch)
    owner = headers(portal, "provider")
    user, lead = people["title-user"], people["neighbor"]
    for subject, leader in (("title-user", False), ("neighbor", True)):
        portal.put(
            "/api/workspace/memberships",
            headers=admin,
            json={"subject": subject, "unit_id": "field", "leader": leader},
        ).raise_for_status()
    _, url = publish(portal, owner)
    project = portal.get("/api/me", headers=user).json()["personal_project"]
    row = (
        portal.post(
            url + "/requests",
            headers=user,
            json={"reason": "利用", "environment": "sandbox", "project": project, "personal": True},
        )
        .raise_for_status()
        .json()
    )
    path = "/api/requests/" + row["id"]
    portal.post(
        path, headers=owner, json={"reason": "確認", "revision": row["revision"], "action": "approve"}
    ).raise_for_status()
    (grant,) = portal.get("/api/managed-grants", headers=lead).raise_for_status().json()
    portal.delete(
        "/api/workspace/memberships", params={"subject": "title-user", "unit_id": "field"}, headers=admin
    ).raise_for_status()
    assert portal.get("/api/managed-grants", headers=lead).json() == []
    assert (
        portal.post(
            path,
            headers=lead,
            json={"reason": "終了", "revision": grant["revision"], "action": "revoke"},
        ).status_code
        == 403
    )


def test_directory_failure_during_personal_revocation(portal, monkeypatch):
    """所属照会の障害時は個人権限の開示と取消を保留し、提供者は同じ版で取り消せる。"""
    _, people = setup_people(portal, monkeypatch)
    owner = headers(portal, "provider")
    user, lead = people["applicant"], people["approver"]
    _, url = publish(portal, owner)
    project = portal.get("/api/me", headers=user).json()["personal_project"]
    pending = (
        portal.post(
            url + "/requests",
            headers=user,
            json={
                "reason": "個人で利用",
                "environment": "sandbox",
                "project": project,
                "personal": True,
            },
        )
        .raise_for_status()
        .json()
    )
    path = "/api/requests/" + pending["id"]
    approved = (
        portal.post(
            path,
            headers=owner,
            json={"reason": "確認", "revision": pending["revision"], "action": "approve"},
        )
        .raise_for_status()
        .json()
    )
    monkeypatch.setattr(
        "app.apis.organization.managed_grants.federated_members", Mock(side_effect=BotoCoreError())
    )
    assert portal.get("/api/managed-grants", headers=lead).status_code == 503
    revoke = {"reason": "利用終了", "revision": approved["revision"], "action": "revoke"}
    assert portal.post(path, headers=lead, json=revoke).status_code == 503
    assert portal.post(path, headers=owner, json=revoke).raise_for_status().json()["status"] == "revoked"
