"""Authorizerの契約試験と障害診断試験で共有する入力・DB境界を用意する。"""

from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest
from api_auth import authorizer


@pytest.fixture
def incoming(monkeypatch):
    monkeypatch.setenv("ORIGIN_SECRET", "origin")
    return {
        "headers": {"x-tsugite-origin": "origin", "authorization": "Bearer trial"},
        "requestContext": {"requestId": "req", "http": {"method": "GET"}},
        "rawPath": "/api/invoke/catalog/sandbox/project/items",
    }


@pytest.fixture
def policy(monkeypatch):
    db = MagicMock()
    session = MagicMock()
    session.return_value.__enter__.return_value = db
    monkeypatch.setattr(authorizer, "engine", Mock())
    monkeypatch.setattr(authorizer, "Session", session)
    actor = SimpleNamespace(trace_id="session", subject="reader", key_id="key", projects={"project"})
    asset = SimpleNamespace(id="asset", owner="owner", spec='{"paths":{"/items":{"get":{}}}}')
    for name, value in {
        "invocation_actor": actor,
        "retired_units": {},
        "invocation_asset": asset,
        "authorize": None,
        "check_operation": None,
        "attribute": None,
        "emit": None,
    }.items():
        monkeypatch.setattr(authorizer, name, Mock(return_value=value))
    return db, actor, asset
