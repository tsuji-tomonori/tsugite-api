"""呼び出し時点の監査証跡の操作列を実際のAPIで再生する。"""

from copy import deepcopy

import pytest
from app.apis.consumer import gateway
from sqlalchemy.orm import Session
from tsugite_db.models import AccessLog
from tsugite_db.session import engine

from tests.support.catalog import FORM, headers, invocation_headers, publish_asset
from tests.support.quint import histories


def grant(portal, url, user):
    return (
        portal.post(
            url + "/requests",
            headers=user,
            json={"project": "finance", "environment": "sandbox", "reason": "形式照合の合成試験"},
        )
        .raise_for_status()
        .json()
    )


@pytest.mark.parametrize("states", histories("invocationspec"))
def test_invocation_spec_history(portal, monkeypatch, states):
    """再公開後も過去の記録を保ち、正常・上流失敗・転送前拒否を各IDで照合する。"""
    owner, user, admin, auditor = (
        headers(portal, role) for role in ("provider", "consumer", "admin", "auditor")
    )
    asset = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    url = "/api/apis/" + asset
    publish_asset(portal, url, owner, admin).raise_for_status()
    right = grant(portal, url, user)
    (
        portal.post(
            "/api/requests/" + right["id"],
            headers=owner,
            json={"action": "approve", "revision": right["revision"], "reason": "合成の手動承認"},
        ).raise_for_status()
    )
    auth = invocation_headers(portal, user)
    path = "/api/invoke/stock-lookup/sandbox/finance/items"
    traces = {}

    def unavailable(*_args):
        raise RuntimeError("合成の上流通信障害")

    for state in states:
        operation = state["operation"]
        if operation == "publish":
            revision = portal.get(url, headers=owner).raise_for_status().json()["revision"]
            changed = deepcopy(FORM)
            changed["spec"]["info"]["version"] = "2.0"
            changed["offers"] = {"sandbox": {"route": "auto"}}
            portal.put(
                url, headers=owner, params={"revision": revision}, json=changed
            ).raise_for_status()
            publish_asset(portal, url, owner, admin).raise_for_status()
            assert grant(portal, url, user)["status"] == "approved"
        elif operation == "invoke":
            status = state["status"]
            if status == 403:
                portal.put(
                    url + "/suspension", headers=admin, params={"suspended": True}
                ).raise_for_status()
            with monkeypatch.context() as transient:
                if status == 502:
                    transient.setattr(gateway, "dispatch", unavailable)
                response = portal.get(path, headers=auth)
            assert response.status_code == status
            traces[state["id"]] = response.headers["x-request-id"]
        elif operation == "legacy":
            with Session(engine()) as db, db.begin():
                db.add(
                    AccessLog(
                        request_id="legacy-spec-trace",
                        actor="consumer",
                        owner="supply",
                        asset_id=asset,
                        project="finance",
                        environment="sandbox",
                        method="GET",
                        operation="/items",
                        status=200,
                        duration_ms=1,
                    )
                )
            traces[state["id"]] = "legacy-spec-trace"
        elif operation in {"audit", "personal"}:
            scoped = operation == "audit"
            params = {"request_id": traces[state["id"]], "scope": "audit" if scoped else "personal"}
            viewer = auditor if scoped else user
            row = (
                portal.get("/api/access-logs/detail", headers=viewer, params=params)
                .raise_for_status()
                .json()
            )
            assert row.get("spec_api_version", "") == state["visibleVersion"]
            if not scoped:
                assert "spec_api_version" not in row
            assert (
                portal.get(
                    "/api/access-logs/detail",
                    headers=owner,
                    params={"scope": "audit", "request_id": traces[state["id"]]},
                ).status_code
                == 403
            )
        else:
            assert operation == "none"
        for record in state["recorded"]["#set"]:
            request_id, code, version = record["#tup"]
            row = (
                portal.get(
                    "/api/access-logs/detail",
                    headers=auditor,
                    params={"scope": "audit", "request_id": traces[request_id]},
                )
                .raise_for_status()
                .json()
            )
            assert row["status"] == code
            assert row.get("spec_api_version", "") == version
