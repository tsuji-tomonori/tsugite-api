"""要件から導いた同じ認可行列をCedar単体とHTTP・DB境界で再生する。"""

import json
import re
from contextlib import contextmanager
from functools import wraps
from unittest.mock import Mock

import pytest
from api_auth import authorizer
from app.apis.consumer import gateway
from app.authorization import invocation, policy
from app.authorization.boundary import portal_access
from app.authorization.contract import INVOKE_METHODS, PORTAL
from app.authorization.load import policies
from app.core.auth import Actor, current
from app.core.catalog import right_id
from app.core.workspace import private_project
from cedarpy import is_authorized
from fastapi import HTTPException
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import Session
from starlette.responses import Response
from tsugite_db.models import Access, Asset, DirectoryTree, PortalKey
from tsugite_db.session import engine

from tests.support.catalog import FORM, headers
from tests.support.quint import CASES, decisions, histories


def identity(flags):
    owners = frozenset(
        project
        for role, project in [("targetOwner", "supply"), ("otherOwner", "finance")]
        if role in flags
    )
    return Actor(
        "provider",
        owners,
        owners,
        "auditor" in flags,
        False,
        admin="admin" in flags,
        leads=frozenset({"team"}) if "leader" in flags else frozenset(),
        departments=frozenset({"readers"}) if "scope" in flags else frozenset(),
    )


def test_all_portal_actions_have_formal_cases():
    """経路や画面の認可アクションを追加したときは要件由来の再生ケースを必須とする。"""
    actions = [
        states[-1]["operation"] for name, states in CASES.items() if name.startswith("portalaccess.")
    ]
    assert sorted(actions) == sorted(PORTAL)


@pytest.mark.parametrize("states", histories("portalaccess"))
def test_portal_permissions_unit(states):
    """担当範囲、兼務と審査種別の全組合せでCedarの単体判定が形式仕様に一致する。"""
    state = states[-1]
    for _, flags, expected in decisions(state):
        assert (
            policy.allowed(
                identity(flags),
                state["operation"],
                "supply",
                publication="publication" in flags,
                interest=bool({"admin", "scope"} & flags),
            )
            is expected
        ), flags


@contextmanager
def observe_portal_writes():
    """拒否されたポータル操作がDBに書き込みを発行した場合、ロールバックを含めて検出する。"""
    statements = []
    database = engine()

    def observe(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().split(None, 1)[0].upper() not in {"SELECT", "PRAGMA"}:
            statements.append(statement.split(None, 1)[0])

    event.listen(database, "before_cursor_execute", observe)
    try:
        yield
    finally:
        event.remove(database, "before_cursor_execute", observe)
    assert not statements, statements


def probe_routes(portal, routes, state, key, monkeypatch):
    """本番の依存関係が許可した地点で止め、全経路の拒否と許可を副作用なしで観測する。"""

    @wraps(portal_access)
    def observe(*args, **kwargs):
        portal_access(*args, **kwargs)
        raise HTTPException(418, "認可済み")

    witnesses = {}
    for _, flags, expected in decisions(state):
        witnesses.setdefault(expected, flags)
    with monkeypatch.context() as patch, TestClient(portal.app) as client:
        for route in sorted(routes):
            method, template = route.split(" ")
            path = re.sub(r"{[^}]+}", key, template)
            body = None
            if state["operation"] == "register":
                body = FORM
            if state["operation"] == "review_trial":
                body = trial_body(False)
            with observe_portal_writes():
                assert client.request(method, path, json=body).status_code == 401, route
            for expected, flags in witnesses.items():
                actor = identity(flags)
                patch.setitem(portal.app.dependency_overrides, current, lambda: actor)
                if expected:
                    with patch.context() as allowed:
                        allowed.setitem(portal.app.dependency_overrides, portal_access, observe)
                        assert client.request(method, path, json=body).status_code == 418, route
                else:
                    with observe_portal_writes():
                        response = client.request(method, path, json=body)
                        assert response.status_code == 403, (route, flags, response.text)
            patch.delitem(portal.app.dependency_overrides, current)


def trial_body(publication):
    return {
        "flow": [{"reviewer": "admin"}],
        "publication": publication,
        "owner": "supply",
        "applicant": "provider",
        "project": "supply",
        "environment": "sandbox",
    }


def portal_request(portal, action, key, mask, flags):
    match action:
        case "member":
            return portal.get("/api/me")
        case "admin":
            return portal.get("/api/members")
        case "interest":
            return portal.get("/api/catalog-interest")
        case "audit":
            return portal.get("/api/audit/stop-reason", params={"kind": "unit", "key": "team"})
        case "asset_owner":
            return portal.get(f"/api/apis/{key}/policy")
        case "provider":
            return portal.post("/api/tag-preview", json={"name": "在庫"})
        case "register":
            return portal.post("/api/apis", json={**FORM, "slug": f"model-{mask}"})
        case "review_trial":
            return portal.post("/api/review-flow-trial", json=trial_body("publication" in flags))
        case _:
            raise AssertionError(action)


@pytest.mark.parametrize("states", histories("portalaccess"))
def test_portal_permissions_integration(states, portal, monkeypatch):
    """全経路の登録先、本人照会の画面集合、代表APIの応答を同じ権限行列に照合する。"""
    state = states[-1]
    action = state["operation"]
    runtime = portal.app.state.cedar_actions
    routes = {
        f"{method} {route.path}"
        for route in iter_route_contexts(portal.app.routes)
        if isinstance(route.original_route, APIRoute)
        for method in route.methods
        if runtime.get((id(route.original_route), method)) == action
    }
    assert routes == set(state["apis"]["#set"])
    screens = set(state["screens"]["#set"])
    assert screens == {path for path, bound in policy.SCREEN_ACTIONS.items() if bound == action}
    key = (
        portal.post("/api/apis", headers=headers(portal, "provider"), json=FORM)
        .raise_for_status()
        .json()["id"]
    )
    units = {
        "readers": {
            "id": "readers",
            "name": "閲覧部",
            "kind": "department",
            "parent": "",
            "interest_access": "members",
        },
    }
    if action == "audit":
        units["team"] = {"id": "team", "name": "担当部署", "kind": "department", "parent": ""}
    with Session(engine()) as db:
        db.merge(DirectoryTree(id="tree", units=json.dumps(units)))
        db.commit()
    probe_routes(portal, routes, state, key, monkeypatch)
    monkeypatch.setitem(portal.app.dependency_overrides, current, lambda: actor)
    for mask, flags, expected in decisions(state):
        actor = identity(flags)
        if screens:
            visible = set(portal.get("/api/me").raise_for_status().json()["allowed_screens"])
            assert visible & screens == (screens if expected else set()), flags
        if routes:
            response = portal_request(portal, action, key, mask, flags)
            assert response.status_code == (
                (201 if action == "register" else 200) if expected else 403
            ), f"[review-trial] {action} {flags} {response.status_code}"


@pytest.mark.parametrize("states", histories("invocationaccess"))
def test_invocation_permissions_unit(states):
    """呼び出し条件の全組合せでCedarが診断エラーなく形式仕様と同じ可否を返す。"""
    state = states[-1]
    assert set(INVOKE_METHODS) == set(state["methods"]["#set"])
    for _, flags, expected in decisions(state):
        result = is_authorized(
            {
                "principal": {"type": "Caller", "id": "caller"},
                "action": {"type": "Action", "id": "invoke"},
                "resource": {"type": "Product", "id": "product"},
                "context": {name: name in flags for name, _ in state["axes"]["#map"]},
            },
            policies("invocation", invocation.SCHEMA),
            [],
            invocation.SCHEMA,
        )
        assert not result.diagnostics.errors
        assert result.allowed is expected, flags


@pytest.mark.parametrize("states", histories("invocationaccess"))
def test_invocation_permissions_integration(states, portal, monkeypatch):
    """全32条件でDBから組み立てた判定をAuthorizer・HTTP応答・上流転送回数に照合する。"""
    operation = FORM["spec"]["paths"]["/items"]["get"]
    methods = sorted(states[-1]["methods"]["#set"])
    spec = {**FORM["spec"], "paths": {"/items": {m.lower(): operation for m in methods}}}
    key = (
        portal.post("/api/apis", headers=headers(portal, "provider"), json={**FORM, "spec": spec})
        .raise_for_status()
        .json()["id"]
    )
    upstream = Mock(return_value=Response(status_code=200))
    monkeypatch.setattr(gateway, "dispatch", upstream)
    monkeypatch.setenv("ORIGIN_SECRET", "local-formal-test")
    monkeypatch.setitem(portal.app.dependency_overrides, gateway.invoker, lambda: actor)
    monkeypatch.setattr(authorizer, "invocation_actor", lambda *_: actor)
    for mask, flags, expected in decisions(states[-1]):
        project = private_project("caller") if "personal" in flags else "finance"
        projects = frozenset({project}) if "member" in flags else frozenset()
        actor = Actor("caller", projects, frozenset(), False, False, key_id=f"key-{mask}", generation=1)
        with Session(engine()) as db:
            db.merge(
                PortalKey(
                    id=actor.key_id,
                    project=project,
                    creator="caller",
                    name="検証",
                    kind="personal",
                    digest="model",
                    scopes="[]",
                    mode="bearer",
                    config='{"operations":{}}',
                )
            )
            db.merge(
                Access(
                    id=right_id(key, project, "sandbox"),
                    asset_id=key,
                    project=project,
                    environment="sandbox",
                    reason="検証",
                    status="approved" if "approved" in flags else "pending",
                )
            )
            db.get(Asset, key).policy = json.dumps(
                {"visibility": "all" if "audience" in flags else "restricted"}
            )
            db.merge(
                DirectoryTree(
                    id="tree",
                    units=json.dumps(
                        {
                            project: {
                                "id": project,
                                "name": project,
                                "kind": "project",
                                "parent": "",
                                "stopped": "stopped" in flags,
                            }
                        }
                    ),
                )
            )
            db.commit()
        path = f"/api/invoke/{key}/sandbox/{project}/items"
        event = {
            "rawPath": path,
            "requestContext": {"requestId": f"model-{mask}", "http": {"method": "GET"}},
            "headers": {"authorization": "Bearer local", "x-tsugite-origin": "local-formal-test"},
        }
        for method in methods:
            event["requestContext"]["requestId"] = f"model-{mask}-{method}"
            event["requestContext"]["http"]["method"] = method
            assert authorizer.handler(event, None)["isAuthorized"] is expected, (method, flags)
            before = upstream.call_count
            response = portal.request(method, path)
            assert response.status_code == (200 if expected else 403), (method, flags, response.text)
            assert upstream.call_count - before == int(expected), (method, flags)
