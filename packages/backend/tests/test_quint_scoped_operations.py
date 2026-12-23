"""同じ本人と共有利用先で、全体の操作制限と対象環境の条件を実APIに再生する。"""

import pytest

from tests.support.catalog import approved, headers, invocation_headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("scopedoperations"))
def test_scoped_operation_formal_replay(portal, monkeypatch, states):
    """片方の環境だけの追加制限と商品全体の設定の積集合を比較する。"""
    from api_auth.authorizer import handler

    monkeypatch.setenv("ORIGIN_SECRET", "synthetic-origin")
    owner, user = (headers(portal, name) for name in ("provider", "consumer"))
    _, product, sandbox = approved(portal, owner, user)
    grant = (
        portal.post(
            product + "/requests",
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
    auth = invocation_headers(portal, user)
    url = product + "/operation-policy"
    for index, state in enumerate(states):
        global_setting = {"subject": "consumer", "operations": None if state["globalAllowed"] else []}
        portal.put(url, headers=owner, json=global_setting).raise_for_status()
        scoped = {
            **global_setting,
            "project": "finance",
            "environment": "sandbox",
            "operations": [] if state["limited"] else None,
        }
        portal.put(url, headers=owner, json=scoped).raise_for_status()
        path = sandbox.replace("/sandbox/", "/" + state["target"] + "/")
        result = handler(
            {
                "requestContext": {
                    "http": {"method": "GET"},
                    "requestId": f"scoped-operation-formal-{index}",
                },
                "rawPath": path,
                "headers": {
                    "x-tsugite-origin": "synthetic-origin",
                    "authorization": auth["Authorization"],
                },
            },
            None,
        )
        assert result["isAuthorized"] == (state["response"] == 200)
        assert portal.get(path, headers=auth).status_code == state["response"]
