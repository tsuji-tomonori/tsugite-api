"""提供元の明示共有を形式ケースから実APIに再生する。"""

from uuid import uuid4

import pytest
from test_provider_inquiries import PATH, create_asset

from tests.support.catalog import headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("providerinquiries"))
def test_provider_inquiry_policy_replay(states, portal):
    """明示共有と割当状態の各ステップで、読み許可の条件と実APIを照合する。"""
    user, provider, other, admin = (
        headers(portal, key) for key in ("consumer", "provider", "auditor", "admin")
    )
    asset = create_asset(portal, provider)
    receipt = uuid4()
    url = PATH + "/" + receipt.hex
    revision = 1
    for state in states:
        op = state["operation"]
        if op == "submit":
            response = portal.post(
                PATH,
                headers=user,
                json={
                    "inquiry_id": str(receipt),
                    "asset_id": asset["id"],
                    "title": "合成件名",
                    "question": "合成の問い合わせです。",
                    "share_with_provider": state["shared"],
                },
            )
            assert response.status_code == state["response"]
        elif op in ("allocate", "revoke"):
            response = portal.put(
                url + "/assignment",
                headers=admin,
                json={
                    "assignee": "provider" if state["assigned"] else None,
                    "revision": revision,
                },
            )
            assert response.status_code == state["response"]
            revision = response.json()["revision"]
        elif op == "read":
            response = portal.get(url, headers=provider if state["viewer"] == "assignee" else other)
            assert response.status_code == state["response"]
        personal = portal.get(PATH, headers=user).raise_for_status().json()
        assert bool(personal) is state["shared"]
        tasks = (
            portal.get(PATH, params={"scope": "assigned"}, headers=provider).raise_for_status().json()
        )
        assert bool(tasks) is state["assigned"]
