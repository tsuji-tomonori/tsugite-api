"""条件分岐、独立した並列承認、全件合流を公開・利用申請の両APIで照合する。"""

import pytest
from app.core.review_flow import pending_nodes, select_node, start_flow
from fastapi import HTTPException

from packages.tools.design.requirement_formalization import (
    ApprovalState,
    approval_allowed,
    approval_transition,
)
from tests.support.catalog import FORM, headers
from tests.support.quint import histories


def review_flow(project, required):
    return [
        {"reviewer": "admin", "after": []},
        {
            "reviewer": f"member/{project}",
            "when": {
                "field": "environment",
                "value": "sandbox" if required else "staging",
                "matches": True,
            },
            "after": [],
        },
        {"reviewer": "admin", "after": [0, 1]},
    ]


@pytest.mark.parametrize("states", histories("approvalflow"))
def test_review_nodes_unit(states):
    """依存する全段階が揃うまでは合流できず、済んだ段階と条件対象外の段階は選択できない。"""
    flow = review_flow("supply", states[1]["required"])
    progress = start_flow(flow, {"sandbox"}, "supply", set())
    reference = ApprovalState(required=states[1]["required"])
    for state in states[2:]:
        node = state["node"]
        expected = approval_allowed(reference, node, self_decision=state["applicant"])
        assert (state["response"] == 200) == expected
        reference = approval_transition(reference, node, self_decision=state["applicant"])
        assert (reference.first, reference.second, reference.finished) == (
            state["first"],
            state["second"],
            state["finished"],
        )
        if state["applicant"]:
            continue  # 本人の認可は両APIで観測し、ここでは経路の遷移を検証する。
        ready = pending_nodes(progress)
        if state["response"] == 200:
            assert select_node(ready, node) == node
            progress["completed"].append(node)
        else:
            with pytest.raises(HTTPException) as denied:
                select_node(ready, node)
            assert denied.value.status_code == state["response"]
    assert not pending_nodes(progress)


@pytest.mark.parametrize("states", histories("approvalflow"))
def test_parallel_review_integration(states, portal):
    """本人・重複・早すぎる判断を拒否し、指定の担当が承認した段階だけを両APIに記録する。"""
    admin, owner, user = (headers(portal, who) for who in ("admin", "provider", "consumer"))
    members = {}
    for project in ("supply", "finance"):
        email = f"{project}@example.test"
        portal.post(
            "/api/members",
            headers=admin,
            json={"email": email, "full_name": "審査 太郎", "project": project},
        ).raise_for_status()
        members[project] = headers(portal, email)
    required = states[1]["required"]
    flow = review_flow("supply", required)
    policy = "/api/publication-policy"
    assert portal.put(policy, headers=owner, json={"flow": flow}).status_code == 403
    portal.put(policy, headers=admin, json={"flow": flow}).raise_for_status()
    assert portal.get(policy, headers=owner).json()["flow"][2]["after"] == [0, 1]
    row = (
        portal.post(
            "/api/apis",
            headers=owner,
            json={
                **FORM,
                "offers": {"sandbox": {"route": "flow", "flow": review_flow("finance", required)}},
            },
        )
        .raise_for_status()
        .json()
    )
    url = "/api/apis/" + row["id"]
    row = portal.put(url + "/publication?published=true", headers=owner).raise_for_status().json()
    portal.put(policy, headers=admin, json={"revision": 1, "steps": ["admin"]}).raise_for_status()
    assert not portal.get(url, headers=owner).json()["can_review_publication"], (
        "[publication.self.review]"
    )
    listed = portal.get("/api/publication-requests", headers=admin).raise_for_status().json()[0]
    assert listed["reviewable"] == [0] and listed["publication_nodes"][2]["state"] == "waiting"
    asset_id = row["id"]
    for scope in ("publication", "usage"):
        member = members["supply" if scope == "publication" else "finance"]
        applicant = owner if scope == "publication" else user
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
            revision = row["revision"]
            payload = {"revision": revision, "reason": f"段階{i}", "node": i}
            who = applicant if state["applicant"] else (member if i == 1 else admin)
            if scope == "publication":
                result = portal.post(
                    url + "/publication-decisions", headers=who, json={**payload, "approved": True}
                )
                row = portal.get(url, headers=owner).raise_for_status().json()
                history = (
                    portal.get(
                        "/api/audit",
                        headers=admin,
                        params={"asset_id": asset_id, "action": "publication.approve"},
                    )
                    .raise_for_status()
                    .json()
                )
                expected_notes = [
                    f"{flow[j]['reviewer']} 段階{j}"
                    for j, flag in enumerate(("first", "second", "finished"))
                    if state[flag]
                ]
                assert sorted(entry["detail"] for entry in history) == sorted(expected_notes), (
                    "[publication.approve.history]"
                )
                if not row["published"]:
                    assert [n["state"] == "approved" for n in row["publication_nodes"]] == [
                        state["first"],
                        state["second"],
                        state["finished"],
                    ]
                assert row["published"] == state["finished"]
            else:
                result = portal.post(
                    "/api/requests/" + row["id"], headers=who, json={**payload, "action": "approve"}
                )
                row = portal.get("/api/requests", headers=user).raise_for_status().json()[0]
                expected_nodes = [
                    j for j, flag in enumerate(("first", "second", "finished")) if state[flag]
                ]
                assert sorted(row["application"]["completed"]) == expected_nodes, (
                    "[usage.approve.completed]"
                )
                assert sorted(d["node"] for d in row["application"]["decisions"]) == expected_nodes
                assert (row["status"] == "approved") == state["finished"]
            assert result.status_code == state["response"], result.text
            if state["response"] == 403:
                assert row["revision"] == revision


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
