"""期間上限の通知と観測の形式ケースを、現行の利用操作へ再生する。"""

import pytest

from tests.support.catalog import approved, headers, invocation_headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("quotaobservations"))
def test_project_quota_observation_formal_replay(portal, monkeypatch, states):
    """同一世代・期間の正規操作だけが公開されることを照合する。"""
    from app.apis.organization import alerts

    current = 600
    monkeypatch.setattr(alerts, "time", lambda: current)
    owner, user = (headers(portal, role) for role in ("provider", "consumer"))
    asset, _, path = approved(portal, owner, user)
    caller = invocation_headers(portal, user)
    data = {
        "asset_id": asset,
        "project": "finance",
        "environment": "sandbox",
        "threshold": 1,
        "minutes": 1,
        "stop": True,
    }
    for state in states:
        match state["operation"]:
            case "configure":
                portal.put("/api/alerts", headers=owner, json=data).raise_for_status()
            case "terminal":
                assert portal.get(path, headers=caller).status_code == 200
            case "unrelated":
                assert (
                    portal.get(path.replace("/sandbox/", "/production/"), headers=caller).status_code
                    == 403
                )
            case "reject":
                assert portal.get(path, headers=caller).status_code == 429
            case "next":
                current += 60
        result = portal.get("/api/alerts", headers=owner).raise_for_status().json()[0]["observation"]
        assert result == {
            "threshold_notice_recorded": state["observed"],
            "threshold_response_status": state["status"] or None,
            "project_period_rejection_observed": state["rejected"],
        }
