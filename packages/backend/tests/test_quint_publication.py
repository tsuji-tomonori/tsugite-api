"""公開申請と利用申請の承認者をAPI経由で検証する。"""

from importlib import import_module

import pytest
from fastapi import HTTPException

from tests.support.catalog import FORM, headers, publish_asset
from tests.support.quint import histories


def member(portal, admin, name):
    email = name + "@example.test"
    row = (
        portal.post(
            "/api/members",
            headers=admin,
            json={
                "email": email,
                "full_name": "登録 太郎",
                "project": "supply",
            },
        )
        .raise_for_status()
        .json()
    )
    return row["subject"], headers(portal, email)


@pytest.mark.parametrize("states", histories("publication"))
def test_publication_review(states, portal, monkeypatch):
    """最終承認の接続失敗で申請と版を保持し、再試行で一度だけ掲載する。"""
    admin = headers(portal, "admin")
    subject, applicant = member(portal, admin, "author")
    leader, lead = member(portal, admin, "lead")
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": leader, "unit_id": "supply", "leader": True},
    ).raise_for_status()
    rules = {"guidelines": "接続仕様を確認", "steps": ["unit/supply", "admin"]}
    policy = "/api/publication-policy"
    assert portal.put(policy, headers=applicant, json=rules).status_code == 403
    assert portal.get(policy, headers=applicant).json()["steps"] == ["admin"]
    assert portal.put(policy, headers=admin, json=rules).raise_for_status().json() == {
        **rules,
        "revision": 1,
    }
    assert portal.put(policy, headers=admin, json=rules).status_code == 409
    assert portal.put(policy, headers=admin, json={"steps": []}).status_code == 422
    assert portal.put(policy, headers=admin, json={"steps": ["unit/missing"]}).status_code == 422
    row = (
        portal.post("/api/apis", headers=applicant, json={**FORM, "responsible": "author@example.test"})
        .raise_for_status()
        .json()
    )
    assert row["responsible"] == subject
    url = "/api/apis/" + row["id"]
    submission = (
        portal.put(url + "/publication?published=true", headers=applicant).raise_for_status().json()
    )
    assert not submission["published"]
    assert (submission["publication_position"], submission["publication_total"]) == (1, 2)
    # 設定更新前の申請は、提出したときの二段階を最後までたどる。
    portal.put(policy, headers=admin, json={"revision": 1, "steps": ["admin"]}).raise_for_status()
    assert portal.get(url, headers=lead).json()["publication_guidelines"] == rules["guidelines"]
    assert portal.get("/api/publication-requests", headers=lead).json()[0]["id"] == row["id"]
    users = {"Administrator": admin, "ProjectLeader": lead, "Applicant": applicant}
    publication = import_module("app.apis.provider.publish")

    def unavailable(target):
        raise HTTPException(502, "接続先を確認してください")

    probe = publication.probe
    for state in states[1:]:
        current = portal.get(url, headers=applicant).raise_for_status().json()
        monkeypatch.setattr(publication, "probe", probe if state["connected"] else unavailable)
        result = portal.post(
            url + "/publication-decisions",
            headers=users[state["caller"]["tag"]],
            json={"approved": True, "revision": current["revision"], "reason": "仕様を確認"},
        )
        assert result.status_code == state["response"], result.text
        assert bool(portal.get("/api/apis", headers=admin).json()) == state["listed"]
        progress = portal.get(url, headers=applicant).raise_for_status().json()
        assert progress["published"] == state["listed"]
        assert [release["number"] for release in progress["releases"]] == list(
            range(state["releases"], 0, -1)
        )
        if state["response"] == 502:
            assert progress["revision"] == current["revision"]
        if state["listed"]:
            assert progress["publication_steps"] == []
            assert progress["publication_position"] is None
        else:
            assert progress["publication_steps"] == rules["steps"]
            assert progress["publication_total"] == 2
            assert progress["publication_stage"] == rules["steps"][state["stage"]]
            assert progress["publication_position"] == state["stage"] + 1


@pytest.mark.parametrize("states", histories("publicationchanges"))
def test_publication_rejection_and_edits(states, portal):
    """公開申請の却下・修正・取り下げは以前の申請を終了し、古い判断では公開できない。"""
    owner, admin = headers(portal, "provider"), headers(portal, "admin")
    asset = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + asset["id"]
    publish = url + "/publication?published=true"
    reason = {"approved": False, "reason": "責任者を確認", "revision": asset["revision"]}
    assert (
        portal.post("/api/apis/missing/publication-decisions", headers=admin, json=reason).status_code
        == 404
    )
    assert portal.put("/api/apis/missing/publication?published=true", headers=owner).status_code == 404
    for state in states[1:]:
        op = state["operation"]
        current = portal.get(url, headers=owner).raise_for_status().json()
        if op == "submit":
            result = portal.put(publish, headers=owner)
        elif op == "edit":
            result = portal.put(url, headers=owner, params={"revision": current["revision"]}, json=FORM)
        elif op == "withdraw":
            result = portal.put(url + "/publication?published=false", headers=owner)
        else:
            if op == "reject":
                reason["revision"] = current["revision"]
            result = portal.post(url + "/publication-decisions", headers=admin, json=reason)
        assert result.status_code == state["response"], result.text
        product = portal.get(url, headers=owner).raise_for_status().json()
        assert (product["publication_stage"] == "admin") == state["pending"]
        assert not product["published"]
    assert portal.get("/api/publication-requests", headers=admin).json() == []


@pytest.mark.parametrize("states", histories("usagereview"))
def test_named_and_project_usage_approvals(states, portal):
    """指名された利用者と提供プロジェクトのリーダーが順番に承認した場合だけ利用権を発行する。"""
    owner, applicant, admin = (headers(portal, who) for who in ("provider", "consumer", "admin"))
    subject, lead = member(portal, admin, "leader")
    portal.put(
        "/api/workspace/memberships",
        headers=admin,
        json={"subject": subject, "unit_id": "supply", "leader": True},
    ).raise_for_status()
    form = {
        **FORM,
        "offers": {"sandbox": {"route": "custom", "steps": ["person/admin", "project_leader"]}},
    }
    row = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()
    assert row["responsible"] is None and row["owner"] == "supply"
    url = "/api/apis/" + row["id"]
    publish_asset(portal, url, owner).raise_for_status()
    grant = (
        portal.post(
            url + "/requests",
            headers=applicant,
            json={"project": "finance", "environment": "sandbox", "reason": "接続"},
        )
        .raise_for_status()
        .json()
    )
    actors = {"Provider": owner, "NamedPerson": admin, "ProjectLeader": lead}
    for state in states[1:]:
        response = portal.post(
            "/api/requests/" + grant["id"],
            headers=actors[state["caller"]["tag"]],
            json={"action": "approve", "reason": "用途確認", "revision": grant["revision"]},
        )
        assert response.status_code == state["response"], response.text
        grant = next(
            row
            for row in portal.get("/api/requests", headers=applicant).json()
            if row["id"] == grant["id"]
        )
        expected_stage = {
            "NamedPerson": "person/admin",
            "ProjectLeader": "project_leader",
            "Finished": "",
        }
        assert (grant["stage"] or "") == expected_stage[state["stage"]["tag"]]
        assert (grant["status"] == "approved") == state["approved"]
    assert grant["status"] == "approved"


def test_external_contact_is_resolved_to_stable_identity(portal, monkeypatch):
    """外部登録の有効な利用者をメールから識別子に解決し、照会障害時は申請も条件変更も確定しない。"""
    from unittest.mock import Mock

    from app.core import publication
    from botocore.exceptions import EndpointConnectionError

    owner, admin = headers(portal, "provider"), headers(portal, "admin")
    client = Mock()
    fetch = client.get_paginator.return_value.paginate
    fetch.return_value = [
        {"Users": [{"Enabled": True, "Attributes": [{"Name": "sub", "Value": "existing-user"}]}]}
    ]
    monkeypatch.setattr(publication, "settings", lambda: {"pool_id": "external-pool"})
    monkeypatch.setattr(publication, "local_demo", lambda: False)
    monkeypatch.setattr(publication.boto3, "client", lambda _: client)
    form = {**FORM, "responsible": "external@example.test"}
    row = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()
    assert row["responsible"] == "existing-user"
    fetch.assert_called_with(UserPoolId="external-pool", Filter='email = "external@example.test"')
    policy = {"steps": ["person/external@example.test"]}
    assert portal.put("/api/publication-policy", headers=admin, json=policy).raise_for_status().json()[
        "steps"
    ] == ["person/existing-user"]
    url = "/api/apis/" + row["id"]
    fetch.side_effect = EndpointConnectionError(endpoint_url="https://identity.invalid")
    assert portal.put(url + "/publication?published=true", headers=owner).status_code == 503
    assert (
        portal.put(url, headers=owner, params={"revision": row["revision"]}, json=form).status_code
        == 503
    )
    assert (
        portal.put("/api/publication-policy", headers=admin, json={**policy, "revision": 1}).status_code
        == 503
    )
    assert not portal.get(url, headers=owner).json()["publication_stage"]
    fetch.side_effect = None
    fetch.return_value = [{"Users": []}]
    assert (
        portal.put(url, headers=owner, params={"revision": row["revision"]}, json=form).status_code
        == 422
    )


def test_existing_publication_progress(portal):
    """旧形式の申請の現在地を申請時の順番から復元し、却下・取り下げ・再申請を区別する。"""
    import json

    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from tsugite_db.models import Asset, Event
    from tsugite_db.session import engine

    owner, admin = headers(portal, "provider"), headers(portal, "admin")
    rules = {"steps": ["admin", "admin", "project_leader"]}
    portal.put("/api/publication-policy", headers=admin, json=rules).raise_for_status()
    asset = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    key = asset["id"]
    url = "/api/apis/" + key
    submit = url + "/publication?published=true"
    draft = portal.get(url, headers=owner).raise_for_status().json()
    assert draft["publication_steps"] == rules["steps"] and draft["publication_position"] is None
    submitted = portal.put(submit, headers=owner).raise_for_status().json()
    decision = {"approved": True, "reason": "確認済み", "revision": submitted["revision"]}
    portal.post(url + "/publication-decisions", headers=admin, json=decision).raise_for_status()
    with Session(engine()) as db:
        row = db.get(Asset, key)
        pending = json.loads(row.publication_request)
        del pending["steps"]
        row.publication_request = json.dumps(pending)
        db.commit()
    old = portal.get(url, headers=owner).raise_for_status().json()
    assert old["publication_steps"] == rules["steps"]
    assert (old["publication_position"], old["publication_total"]) == (2, 3)
    with Session(engine()) as db:
        event = db.scalars(
            select(Event).where(Event.asset_id == key, Event.action == "publication.submit")
        ).one()
        db.delete(event)
        db.commit()
    incomplete = portal.get(url, headers=owner).raise_for_status().json()
    assert incomplete["publication_stage"] == "admin" and incomplete["publication_position"] is None
    assert incomplete["publication_steps"] == []
    decision.update(approved=False, reason="仕様を修正してください", revision=old["revision"])
    portal.post(url + "/publication-decisions", headers=admin, json=decision).raise_for_status()
    rejected = portal.get(url, headers=owner).raise_for_status().json()
    assert (
        rejected["publication_outcome"] == "rejected"
        and rejected["publication_reason"] == decision["reason"]
    )
    assert rejected["publication_position"] is None
    assert portal.put(submit, headers=owner).raise_for_status().json()["publication_position"] == 1
    portal.put(url + "/publication?published=false", headers=owner).raise_for_status()
    withdrawn = portal.get(url, headers=owner).raise_for_status().json()
    assert withdrawn["publication_outcome"] == "withdrawn" and withdrawn["publication_reason"] == ""


@pytest.mark.parametrize(
    "outcome",
    [
        pytest.param("withdrawn", marks=pytest.mark.case_detail("取り下げた後に次回の承認経路が見える")),
        pytest.param("rejected", marks=pytest.mark.case_detail("却下された後に次回の承認経路が見える")),
    ],
)
def test_owner_can_see_next_graph_publication(portal, outcome):
    """終了した公開審査の提供者が、次回の先行段階と分岐条件を確認できる。"""
    owner, admin = headers(portal, "provider"), headers(portal, "admin")
    policy = "/api/publication-policy"
    old_flow = [
        {"reviewer": "admin"},
        {"reviewer": "provider", "after": [0]},
    ]
    portal.put(policy, headers=admin, json={"flow": old_flow}).raise_for_status()
    asset = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + asset["id"]
    assert "publication_next_flow" not in portal.get(url, headers=owner).raise_for_status().json()
    submitted = portal.put(url + "/publication?published=true", headers=owner).raise_for_status().json()

    condition = {"field": "environment", "value": "sandbox", "matches": True}
    new_flow = [
        {"reviewer": "admin", "after": []},
        {"reviewer": "project_leader", "after": [0], "when": condition},
        {"reviewer": "admin", "after": [0]},
    ]
    portal.put(policy, headers=admin, json={"flow": new_flow, "revision": 1}).raise_for_status()
    active = portal.get(url, headers=owner).raise_for_status().json()
    assert active["publication_nodes"] == [
        {"reviewer": "admin", "state": "ready"},
        {"reviewer": "provider", "state": "waiting"},
    ]
    assert "publication_next_flow" not in active
    if outcome == "withdrawn":
        portal.put(url + "/publication?published=false", headers=owner).raise_for_status()
    else:
        portal.post(
            url + "/publication-decisions",
            headers=admin,
            json={
                "node": 0,
                "approved": False,
                "revision": submitted["revision"],
                "reason": "接続仕様の説明を追記してください",
            },
        ).raise_for_status()
    ended = portal.get(url, headers=owner).raise_for_status().json()
    assert ended["publication_outcome"] == outcome and ended["publication_nodes"] == []
    observed = ended.get("publication_next_flow")
    assert observed is not None, "[publication-next-flow]"
    assert [(node["reviewer"], node["after"], node.get("when")) for node in observed] == [
        ("admin", [], None),
        ("project_leader", [0], condition),
        ("admin", [0], None),
    ]
