"""同意と環境別の部署条件、最短のトークン上限を形式ケースから通常の実装へ再生する。"""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from app.core import credential_policy
from app.core.grant_decisions import initialize_grant
from app.core.offers import submission
from app.schemas.catalog.access import Apply
from fastapi import HTTPException

from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("environmentoffers"))
def test_environment_offer_formal_policy(states, monkeypatch):
    """各形式手順と同じ入力で、対象環境の承認状態とトークン期限を独立に判定する。"""
    db = Mock()
    db.get.return_value = None  # この入力には個別の範囲別操作設定がない。
    for state in states:
        actor = SimpleNamespace(
            departments={"synthetic-match"} if state["matches"] else {"synthetic-other"},
            metadata={"department": {"synthetic-match"} if state["matches"] else {"synthetic-other"}},
            subject="synthetic-person",
            key_id=None,
            issued=100,
            machine=False,
        )
        rules = {
            env: {
                "route": "provider",
                "auto_department": "synthetic-match",
                "token_lifetime_minutes": state[f"{env}Cap"],
                "terms": "合成の利用規約",
            }
            for env in ("sandbox", "production")
        }
        asset = SimpleNamespace(
            id="synthetic-product", offers=json.dumps(rules), policy="{}", revision=1
        )
        environment = state["environment"]
        request = Apply(
            project="synthetic-project",
            environment=environment,
            reason="合成利用",
            offer_version="1",
            terms_accepted=state["consent"],
        )
        result = None
        try:
            result = submission(asset, request, actor)
        except HTTPException as error:
            assert error.status_code == 422
        if result is None:
            status = "absent"
        else:
            _, route, stage = result
            grant = SimpleNamespace(revision=0)
            initialize_grant(grant, asset, actor, request, route)
            status = grant.status
            assert stage == ("provider" if status == "pending" else None)
        assert status == state["status"]

        monkeypatch.setattr(credential_policy, "clock", lambda: 100 + state["elapsed"])
        monkeypatch.setattr(
            credential_policy, "unit_bounds", lambda *_: [{"minutes": state["projectCap"]}]
        )
        monkeypatch.setattr(credential_policy, "minutes", lambda *_: state["productCap"])
        monkeypatch.setattr(credential_policy, "individual", lambda *_: None)
        try:
            credential_policy.check_operation(
                db, asset, actor, "GET /items", "synthetic-project", environment=environment
            )
            allowed = True
        except HTTPException as error:
            assert error.status_code == 401
            allowed = False
        assert allowed == state["allowed"]
