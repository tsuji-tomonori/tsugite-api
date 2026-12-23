"""任意件名の正本ケースを実際の運営問い合わせAPIへ再生する。"""

from uuid import uuid4

import pytest

from tests.support.catalog import headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("inquirytitle"))
def test_optional_inquiry_title_history(states, portal):
    """旧入力、任意件名、再送競合、返信と他人の非公開を同じ受付で読み戻す。"""
    creator, foreign, admin = (headers(portal, who) for who in ("consumer", "provider", "admin"))
    path = "/api/inquiries"
    old, new = uuid4(), uuid4()
    legacy = {"inquiry_id": str(old), "question": "件名がない旧クライアントの本文です"}
    named = {"inquiry_id": str(new), "question": "件名とは異なる、具体的な本文です"}
    for state in states:
        operation = state["operation"]
        if operation == "oldMissing":
            response = portal.post(path, headers=creator, json=legacy)
        elif operation == "oldEmpty":
            response = portal.post(path, headers=creator, json={**legacy, "title": ""})
        elif operation in ("send", "different", "invalidLength", "invalidControl", "foreignResend"):
            title = {
                "send": state["title"],
                "different": "別の件名",
                "invalidLength": "仮" * 121,
                "invalidControl": "改行\nの件名",
                "foreignResend": state["title"],
            }[operation]
            response = portal.post(
                path,
                headers=foreign if operation == "foreignResend" else creator,
                json={**named, "title": title},
            )
        elif operation == "foreign":
            response = portal.get("/api/tasks/INQ-" + new.hex, headers=foreign)
        elif operation == "reply":
            response = portal.put(
                path + f"/{new}/reply", headers=admin, json={"answer": state["answer"]}
            )
        else:
            assert operation == "init"
            continue
        assert response.status_code == state["response"]
        owner_rows = portal.get(path, headers=creator).raise_for_status().json()
        owner_items = {row["inquiry_id"]: row for row in owner_rows}
        assert len(owner_rows) == state["oldCount"] + state["newCount"]
        if state["oldCount"]:
            assert owner_items[old.hex]["title"] is None
            assert owner_items[old.hex]["question"] == legacy["question"]
        if state["newCount"]:
            row = owner_items[new.hex]
            assert row["title"] == state["title"], "[inquiry-title-formal-immutable]"
            assert row["question"] == named["question"] and row["answer"] == (state["answer"] or None)
        assert portal.get(path, headers=foreign).raise_for_status().json() == []
        assert portal.get(path, params={"incoming": True}, headers=foreign).status_code == 403
