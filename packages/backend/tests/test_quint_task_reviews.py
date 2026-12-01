"""完了列の履歴を実際の業務監査から照合する。"""

import pytest
from sqlalchemy.orm import Session
from tsugite_db.models import Event
from tsugite_db.session import engine

from tests.support.board_transactions import fail_audit_commit
from tests.support.catalog import FORM, headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("task_reviews"))
def test_personal_review_history(states, portal):
    """自分が手動で判断した段階だけを役割の異なる二人の完了履歴に返す。"""
    credentials = {k: headers(portal, role) for k, role in (("alice", "provider"), ("bob", "admin"))}
    asset = portal.post("/api/apis", headers=credentials["alice"], json=FORM).raise_for_status().json()
    subjects = {
        key: portal.get("/api/me", headers=token).raise_for_status().json()["subject"]
        for key, token in credentials.items()
    }
    previous = set()
    revisions = {}
    url = "/api/apis/" + asset["id"]
    admin = credentials["bob"]
    if any(state["operation"] == "open" for state in states):
        portal.put(url + "/publication?published=true", headers=credentials["alice"]).raise_for_status()
    for state in states:
        recorded = {tuple(pair["#tup"]) for pair in state["recorded"]["#set"]}
        op, tab = state["operation"], state["tab"]
        if op == "open":
            (card,) = portal.get("/api/publication-requests", headers=admin).raise_for_status().json()
            revisions[tab] = card["revision"]
        elif op in {"fail", "decide"}:
            data = {"revision": revisions[tab], "reason": "bob/publication", "approved": True}
            if op == "fail":
                with fail_audit_commit("publication.approve"):
                    response = portal.post(url + "/publication-decisions", headers=admin, json=data)
            else:
                response = portal.post(url + "/publication-decisions", headers=admin, json=data)
            assert response.status_code == state["status"]
        assert (
            portal.get(url, headers=credentials["alice"]).raise_for_status().json()["published"]
            == state["published"]
        )
        events = (
            portal.get(
                "/api/audit",
                headers=admin,
                params={"asset_id": asset["id"], "action": "publication.approve"},
            )
            .raise_for_status()
            .json()
        )
        assert len(events) == state["audits"]
        with Session(engine()) as db:
            for actor, kind in recorded - previous - {("bob", "publication")}:
                for operation in ("apply", "approve") if kind == "auto" else (kind,):
                    db.add(
                        Event(
                            actor=subjects[actor],
                            action=operation,
                            asset_id=asset["id"],
                            owner="supply",
                            project="finance",
                            environment="sandbox",
                            detail=actor + "/" + kind,
                            request_id=actor + "-" + kind,
                        )
                    )
            db.commit()
        previous = recorded
        rows = (
            portal.get("/api/task-reviews", headers=credentials[state["reader"]])
            .raise_for_status()
            .json()
        )
        assert sorted(row["detail"] for row in rows) == sorted(
            ("admin " if pair["#tup"][1] == "publication" else "") + "/".join(pair["#tup"])
            for pair in state["visible"]["#set"]
        )
        for row in rows:
            assert row["final"] == (row["action"] != "step.approve")
