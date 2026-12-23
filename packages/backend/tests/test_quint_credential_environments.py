"""環境限定認証の有限ケースを実際の公開経路で再生する。"""

import pytest

from tests.support.catalog import FORM, approved, headers
from tests.support.quint import histories


def bearer(token):
    """合成認証情報を呼び出しヘッダーにする。"""
    return {"Authorization": "Bearer " + token}


@pytest.mark.parametrize("states", histories("credentialenvironments"))
def test_replay_credential_environment_scope(portal, states):
    """形式ケースの全操作を承認済み二環境の同じ合成商品で実行する。"""
    owner, user = (headers(portal, role) for role in ("provider", "consumer"))
    asset, resource, _path = approved(portal, owner, user)
    grant = (
        portal.post(
            resource + "/requests",
            headers=user,
            json={"project": "finance", "environment": "production", "reason": "合成確認"},
        )
        .raise_for_status()
        .json()
    )
    portal.post(
        "/api/requests/" + grant["id"],
        headers=owner,
        json={"action": "approve", "revision": grant["revision"], "reason": "合成確認"},
    ).raise_for_status()
    issued = {}
    for state in states:
        scope = state["scope"]
        if scope not in issued:
            data = {
                "name": "形式検証 " + scope,
                "project": "finance",
                "kind": "personal",
                "mode": "bearer",
                "api_ids": [asset],
            }
            if scope != "legacy":
                data["environments"] = {asset: scope}
            token = portal.post("/api/credentials", headers=user, json=data).raise_for_status().json()
            issued[scope] = bearer(token["access_token"])
        result = portal.get(
            f"/api/invoke/{FORM['slug']}/{state['target']}/finance/items",
            headers=issued[scope],
        )
        assert result.status_code == state["response"]
