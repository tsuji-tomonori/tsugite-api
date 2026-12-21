"""停止理由の形式ケースを通常の組織管理・監査APIで再生する。"""

import pytest

from tests.support.catalog import headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("stopreasons"))
def test_stop_reason_history(portal, states):
    """確定した停止だけ記録し、現在の担当資格と専用取得で表示を分ける。"""
    roles = {
        name: headers(portal, subject)
        for name, subject in (
            ("admin", "admin"),
            ("auditor", "auditor"),
            ("leader", "provider"),
            ("member", "consumer"),
        )
    }
    admin = roles["admin"]
    key = "isolated-stop-reason"
    reason = "合成データの定期点検"
    units = f"/api/workspace/units/{key}"
    portal.put(units, headers=admin, json={"kind": "project", "name": "合成確認部署"}).raise_for_status()
    trace = None
    for state in states:
        action = state["actionName"]
        if action == "confirm":
            body = {"stopped": state["nextStopped"]}
            if state["supplied"]:
                body["stop_reason"] = reason
            response = portal.put(f"{units}/state", headers=admin, json=body).raise_for_status()
            if state["records"] != state["priorRecords"]:
                trace = response.headers["X-Request-ID"]
        elif action == "failure":
            assert (
                portal.put(
                    f"{units}/state", headers=admin, json={"stopped": True, "stop_reason": " "}
                ).status_code
                == 422
            )
        elif action == "cancel":
            # この状態には確定リクエストを送らない。実際のボタン操作はブラウザー受入で照合する。
            pass
        elif action == "read":
            role = state["role"]
            if role == "leader":
                portal.put(
                    "/api/workspace/memberships",
                    headers=admin,
                    json={"subject": "provider", "unit_id": key, "leader": state["manages"]},
                ).raise_for_status()
            if state["dedicated"]:
                assert trace is not None
                response = portal.get(
                    "/api/audit/stop-reason",
                    headers=roles[role],
                    params={"kind": "unit", "key": key, "request_id": trace},
                )
                allowed = role in {"admin", "auditor"} or (role == "leader" and state["manages"])
                if allowed:
                    assert response.raise_for_status().json() == {
                        "stop_reason": reason if state["visible"] else None
                    }
                else:
                    assert response.status_code == 403
            else:
                audit = portal.get("/api/audit", headers=roles[role]).raise_for_status()
                assert reason not in audit.text
        else:
            assert action == "none"

        count_fn = portal.get("/api/workspace", headers=admin).raise_for_status()
        unit = next(row for row in count_fn.json()["units"] if row["id"] == key)
        assert unit["stopped"] == state["stopped"]
