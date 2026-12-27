"""同じ初期状態のQuintとHTTPを一操作ずつ再生し、モデル生成に使わない業務例とも比較する。"""

import json
from dataclasses import asdict

from app.apis.consumer import gateway
from fastapi import HTTPException
from sqlalchemy.orm import Session
from starlette.requests import Request
from starlette.responses import Response
from tsugite_db.models import Access
from tsugite_db.session import engine

from packages.tools.design.obligation_trace import ADMIN, HANDOFF
from tests.support.business_examples import CONTROLS, HANDOVER, INTERRUPTED, Outcome
from tests.support.catalog import FORM, headers, invocation_headers, publish_asset
from tests.support.quint import CASES, HTTP_STATUS
from tests.support.table_crud import snapshot

SCENARIOS = {
    "handover": (ADMIN, ADMIN.case, HANDOVER),
    "interrupt": (HANDOFF, HANDOFF.case, INTERRUPTED),
    "control": (HANDOFF, "grants.lifecycleTest", CONTROLS),
}


def administrators(portal):
    first = headers(portal, "admin")
    email = "next@example.test"
    person = (
        portal.post(
            "/api/members",
            headers=first,
            json={"email": email, "full_name": "引継 花子", "project": "supply"},
        )
        .raise_for_status()
        .json()
    )
    people = {"first": "admin", "second": person["subject"]}
    sessions = {"first": first, "second": headers(portal, email)}

    def roster(rows):
        entry = rows["directory_tree"].get(("admin_roles",))
        names = json.loads(entry["units"]) if entry else ["admin"]
        assert set(names) <= set(people.values()), "[admin-identity]"
        return " ".join(k for k, person in people.items() if person in names)

    assert roster(snapshot()) == "first", "[initial-admin]"

    def change(operation):
        caller, person, action = operation.split("-")
        previous = snapshot()
        response = portal.put(
            f"/api/members/{people[person]}/admin-role",
            headers=sessions[caller],
            json={"admin": action == "add"},
        )
        current = snapshot()
        assert previous["affiliations"] == current["affiliations"], "[preserve-membership]"
        delta = int(previous["directory_tree"] != current["directory_tree"])
        assert len(current["audit_events"]) - len(previous["audit_events"]) == delta, "[admin-audit]"
        return Outcome(response.status_code, roster(current), delta)

    return change


def grants(portal, monkeypatch):
    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    key = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    url = f"/api/apis/{key}"
    publish_asset(portal, url, owner).raise_for_status()
    token = invocation_headers(portal, user)
    right = f"{key}/finance/sandbox"
    path = f"/api/invoke/{key}/sandbox/finance/items"
    dispatches = []
    unavailable = False
    assert not snapshot()["access_rights"], "[initial-right]"

    def record(binding, method, endpoint, query, body, metadata):
        dispatches.append((method, endpoint))
        if unavailable:
            raise HTTPException(502, "接続先の応答なし")
        return Response(status_code=200 if (method, endpoint) == ("GET", "/items") else 502)

    monkeypatch.setattr(gateway, "dispatch", record)

    def step(operation):
        nonlocal unavailable
        before = snapshot()["access_rights"]
        requests = len(dispatches)
        if operation == "apply":
            form = {"project": "finance", "environment": "sandbox", "reason": "照合"}
            response = portal.post(url + "/requests", json=form, headers=user)
        elif operation in ("approve", "revoke"):
            revision = before[(right,)]["revision"]
            response = portal.post(
                "/api/requests/" + right,
                headers=owner,
                json={"action": operation, "revision": revision, "reason": "照合"},
            )
        elif operation == "unpublish":
            response = portal.put(url + "/publication?published=false", headers=owner)
        elif operation == "retryApproval":
            response = portal.post(
                "/api/requests/" + right,
                headers=owner,
                json={"action": "approve", "revision": 1, "reason": "照合"},
            )
        elif operation in ("invoke", "upstreamFailure"):
            unavailable = operation == "upstreamFailure"
            response = portal.get(path, headers=token)
            unavailable = False
        elif operation == "revokeBeforeForward":
            checkpoint = []

            async def revoke_during_read(request):
                assert request.url.path == path, "[interrupt-endpoint]"
                with Session(engine()) as writer, writer.begin():
                    grant = writer.get_one(Access, right)
                    assert grant.status == "approved", "[interrupt-precondition]"
                    grant.status = "revoked"
                    grant.revision += 1
                checkpoint.append("committed")
                yield b""

            with monkeypatch.context() as patch:
                patch.setattr(Request, "stream", revoke_during_read)
                response = portal.get(path, headers=token)
            assert checkpoint == ["committed"], "[interrupt-point]"
        else:
            raise ValueError(operation)
        after = snapshot()["access_rights"]
        assert set(after) == {(right,)}, "[right-identity]"
        return Outcome(
            response.status_code,
            after[(right,)]["status"],
            int(before != after),
            len(dispatches) - requests,
        )

    return step


def from_model(scenario):
    claim, name, _ = SCENARIOS[scenario]
    states = CASES[name]
    result = []
    if claim == ADMIN:
        assert states[0]["first"] and not states[0]["second"], "[initial-model-admin]"
    else:
        assert states[0]["status"] == "absent" and states[0]["listed"], "[initial-model-right]"
    for old, new in zip(states, states[1:], strict=False):
        code = HTTP_STATUS[new["outcome"]]
        if claim == ADMIN:
            op = "-".join((new["caller"], new["target"], "add" if new["grant"] else "remove"))
            roles = ("first", "second")
            stored = " ".join(k for k in roles if new[k])
            outcome = Outcome(code, stored, int(any(old[k] != new[k] for k in roles)))
        else:
            assert new["sameEnvironment"] and new["sameProduct"] and new["sameProject"], "[right-key]"
            op = new["operation"]
            outcome = Outcome(
                code, new["status"], int(old["status"] != new["status"]), int(new["forwarded"])
            )
        result.append((op, outcome))
    return result


def compare(node, claim, index, operation, model, observed, expected):
    evidence = {
        "主張": claim.identifier,
        "位置": index,
        "操作": operation,
        "モデル": asdict(model),
        "実測": asdict(observed),
        "業務例": asdict(expected),
    }
    node.user_properties.append(("comparison", json.dumps(evidence, ensure_ascii=False)))
    assert observed.http == model.http, "[model-http]"
    assert observed.forwarded == model.forwarded, "[model-forward]"
    assert observed.stored == model.stored, "[model-stored]"
    assert observed.changed == model.changed, "[model-delta]"
    assert model == expected, "[independent-example]"
