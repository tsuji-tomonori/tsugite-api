"""確定した途中判断の履歴を同じ担当者と実際の業務APIで照合する。"""

import pytest

from packages.backend.tests.test_org_access import setup_people
from packages.backend.tests.test_quint_grants import publish
from tests.support.board_transactions import fail_audit_commit
from tests.support.catalog import headers, invocation_headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("intermediatereview"))
def test_intermediate_review_snapshot_history(states, portal, monkeypatch):
    """失敗・競合は同じ業務状態のまま、確定した判断だけを担当者本人に返す。"""
    _, people = setup_people(portal, monkeypatch)
    owner, lead, applicant = headers(portal, "provider"), people["approver"], people["applicant"]
    purpose = "日次の実績を照合"
    asset, url = publish(portal, owner, offers={"production": {"route": "department_provider"}})
    initial = (
        portal.post(
            url + "/requests",
            headers=applicant,
            json={"project": "field", "environment": "production", "reason": purpose},
        )
        .raise_for_status()
        .json()
    )
    path = "/api/requests/" + initial["id"]
    call = invocation_headers(portal, applicant, "field")
    decision = {"action": "approve", "revision": initial["revision"], "reason": "途中判断の理由"}
    current = initial
    saved = None

    for state in states:
        op = state["operation"]
        if op == "fail":
            with fail_audit_commit("step.approve"):
                response = portal.post(path, headers=lead, json=decision)
            assert response.status_code == state["status"]
        elif op in {"approve", "stale"}:
            response = portal.post(path, headers=lead, json=decision)
            assert response.status_code == state["status"]
            if response.is_success:
                current = response.json()
        elif op == "final":
            response = portal.post(
                path,
                headers=owner,
                json={**decision, "revision": current["revision"], "reason": "最終承認"},
            )
            assert response.status_code == state["status"]
        elif op in {"owner", "neighbor"}:
            assert saved is not None
            viewer = lead if op == "owner" else people["neighbor"]
            response = portal.get("/api/tasks/REV-" + saved["id"], headers=viewer)
            assert response.status_code == state["status"]
            if state["shown"]:
                assert response.json() == saved
        else:
            assert op == "none"

        row = next(
            item
            for item in portal.get("/api/requests", headers=applicant).raise_for_status().json()
            if item["id"] == initial["id"]
        )
        assert (row.get("stage") or "finished") == state["stage"]
        assert (row["status"] == "approved") is state["granted"]
        histories_for_actor = portal.get("/api/task-reviews", headers=lead).raise_for_status().json()
        entries = [item for item in histories_for_actor if item["action"] == "step.approve"]
        assert len(entries) == int(state["saved"])
        if entries:
            entry = entries[0]
            assert entry["review_applicant"] == "applicant"
            assert entry["review_purpose"] == purpose
            assert entry["review_scope"] == "project"
            assert entry["review_next_stage"] == "provider"
            assert entry["detail"] == decision["reason"]
            if saved is not None:
                assert entry == saved
            saved = entry
        status = portal.get(f"/api/invoke/{asset}/production/field/items", headers=call)
        assert status.status_code == (200 if state["granted"] else 403)
