"""完了列の履歴を実際の業務監査から照合する。"""

import pytest
from sqlalchemy.orm import Session
from tsugite_db.models import Event
from tsugite_db.session import engine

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
    for state in states:
        recorded = {tuple(pair["#tup"]) for pair in state["recorded"]["#set"]}
        with Session(engine()) as db:
            for actor, kind in recorded - previous:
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
            "/".join(pair["#tup"]) for pair in state["visible"]["#set"]
        )
