"""条件分岐、独立した並列承認、全件合流を公開・利用申請の両APIで照合する。"""

import pytest

from tests.support.catalog import FORM, headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("approvalflow"))
def test_parallel_review(states, portal):
    """指定プロジェクトの一般メンバーが並列段階を先に判断でき、必要な承認が揃うと最終段階が開く。"""
    admin, owner, user = (headers(portal, who) for who in ("admin", "provider", "consumer"))
    email = "reviewer@example.test"
    portal.post(
        "/api/members",
        headers=admin,
        json={"email": email, "full_name": "審査 太郎", "project": "supply"},
    ).raise_for_status()
    member = headers(portal, email)
    flow = [
        {"reviewer": "admin"},
        {
            "reviewer": "member/supply",
            "when": {"field": "environment", "value": "sandbox" if states[1]["required"] else "staging"},
        },
        {"reviewer": "admin", "after": [0, 1]},
    ]
    policy = "/api/publication-policy"
    assert portal.put(policy, headers=owner, json={"flow": flow}).status_code == 403
    portal.put(policy, headers=admin, json={"flow": flow}).raise_for_status()
    assert portal.get(policy, headers=owner).json()["flow"][2]["after"] == [0, 1]
    row = (
        portal.post(
            "/api/apis",
            headers=owner,
            json={**FORM, "offers": {"sandbox": {"route": "flow", "flow": flow}}},
        )
        .raise_for_status()
        .json()
    )
    url = "/api/apis/" + row["id"]
    row = portal.put(url + "/publication?published=true", headers=owner).raise_for_status().json()
    portal.put(policy, headers=admin, json={"revision": 1, "steps": ["admin"]}).raise_for_status()
    assert not portal.get(url, headers=owner).json()["can_review_publication"]
    listed = portal.get("/api/publication-requests", headers=admin).raise_for_status().json()[0]
    assert listed["reviewable"] == [0] and listed["publication_nodes"][2]["state"] == "waiting"
    for scope in ("publication", "usage"):
        if scope == "usage":
            row = (
                portal.post(
                    url + "/requests",
                    headers=user,
                    json={
                        "reason": "検証",
                        "environment": "sandbox",
                        "project": "finance",
                        "personal": not states[1]["required"],
                    },
                )
                .raise_for_status()
                .json()
            )
            inbox = portal.get("/api/requests?incoming=true", headers=member).raise_for_status().json()
            assert any(r["id"] == row["id"] for r in inbox) == states[1]["required"]
        for state in states[2:]:
            i = state["node"]
            payload = {"revision": row["revision"], "reason": "確認", "node": i}
            who = member if i == 1 else admin
            if scope == "publication":
                result = portal.post(
                    url + "/publication-decisions", headers=who, json={**payload, "approved": True}
                )
                row = portal.get(url, headers=owner).raise_for_status().json()
                completed = (
                    [n["state"] == "approved" for n in row["publication_nodes"]]
                    if not row["published"]
                    else [True, state["required"], True]
                )
                assert row["published"] == state["finished"]
            else:
                result = portal.post(
                    "/api/requests/" + row["id"], headers=who, json={**payload, "action": "approve"}
                )
                row = portal.get("/api/requests", headers=user).raise_for_status().json()[0]
                completed = [j in row["application"]["completed"] for j in range(3)]
                assert (row["status"] == "approved") == state["finished"]
            expected = [state["first"], state["second"], state["finished"]]
            assert result.status_code == (200 if expected[i] else 403), result.text
            assert completed == expected


def test_invalid_review_graph(portal):
    """不正な依存や担当先を拒否し、該当段階がない公開申請を未掲載に保つ。"""
    admin, owner = headers(portal, "admin"), headers(portal, "provider")
    policy = "/api/publication-policy"
    for nodes in (
        [],
        [{"reviewer": "admin", "after": [0]}],
        [{"reviewer": "member/missing"}],
        [{"reviewer": "admin", "when": {"field": "environment", "value": "unknown"}}],
    ):
        assert portal.put(policy, headers=admin, json={"flow": nodes}).status_code == 422
    portal.put(
        policy,
        headers=admin,
        json={"flow": [{"reviewer": "admin", "when": {"field": "environment", "value": "staging"}}]},
    ).raise_for_status()
    row = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + row["id"]
    assert portal.put(url + "/publication?published=true", headers=owner).status_code == 422
    assert not portal.get(url, headers=owner).json()["published"]


def test_skipped_stage_keeps_its_predecessor(portal):
    """条件対象外の中間段階を介しても先行承認を待ち、同一担当の二段階を別々の判断として扱う。"""
    admin, owner = headers(portal, "admin"), headers(portal, "provider")
    flow = [
        {"reviewer": "admin"},
        {
            "reviewer": "admin",
            "after": [0],
            "when": {"field": "project", "value": "supply", "matches": False},
        },
        {"reviewer": "admin", "after": [1]},
        {"reviewer": "admin"},
    ]
    portal.put("/api/publication-policy", headers=admin, json={"flow": flow}).raise_for_status()
    asset = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + asset["id"]
    pending = portal.put(url + "/publication?published=true", headers=owner).raise_for_status().json()
    reason = {"approved": True, "revision": pending["revision"], "reason": "審査済"}
    decide = url + "/publication-decisions"
    assert portal.post(decide, headers=admin, json=reason).status_code == 422
    assert portal.post(decide, headers=admin, json={**reason, "node": 2}).status_code == 403
    portal.post(decide, headers=admin, json={**reason, "node": 3}).raise_for_status()
    assert portal.post(decide, headers=admin, json={**reason, "node": 0}).status_code == 409
    detail = portal.get(url, headers=admin).raise_for_status().json()
    assert detail["reviewable"] == [0]
    closed = (
        portal.post(
            decide, headers=admin, json={**reason, "approved": False, "revision": detail["revision"]}
        )
        .raise_for_status()
        .json()
    )
    assert not closed["published"] and closed["publication_stage"] is None
