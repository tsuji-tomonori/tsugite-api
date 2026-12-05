"""所属・担当・版の組み合わせを公開審査と利用審査で再生する。"""

import pytest

from tests.support.catalog import FORM, headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("taskassignment"))
def test_project_task_assignment(states, portal):
    """プロジェクトの二人が担当を引き継ぎ、本人だけが最新の段階を完了できる。"""
    admin, owner, user = (headers(portal, who) for who in ("admin", "provider", "consumer"))
    tokens, subjects = {}, {}
    for name in ("first", "second"):
        email = name + "@example.test"
        entry = (
            portal.post(
                "/api/members",
                headers=admin,
                json={"email": email, "full_name": name, "project": "supply"},
            )
            .raise_for_status()
            .json()
        )
        subjects[name] = entry["subject"]
        tokens[name] = headers(portal, email)
    portal.put("/api/publication-policy", headers=admin, json={"steps": ["provider"]}).raise_for_status()
    product = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + product["id"]
    portal.put(url + "/publication?published=true", headers=owner).raise_for_status()
    for kind in ("publication", "access"):
        if kind == "access":
            grant = (
                portal.post(
                    url + "/requests",
                    headers=user,
                    json={"reason": "利用", "project": "finance", "environment": "sandbox"},
                )
                .raise_for_status()
                .json()
            )
        key = product["id"] if kind == "publication" else grant["id"]
        inbox = "/api/publication-requests" if kind == "publication" else "/api/requests?incoming=true"
        subjects.update(outside="auditor", applicant="provider" if kind == "publication" else "consumer")
        for step in states:
            card = portal.get(inbox, headers=tokens["first"]).raise_for_status().json()[0]
            params = dict(kind=kind, key=key, node=0, revision=card["revision"])
            assignment = "/api/task-assignment"
            op, who = step["operation"], step["whom"]
            if op == "init":
                rows = (
                    portal.get(assignment, headers=tokens["first"], params=params)
                    .raise_for_status()
                    .json()
                )
                candidates = {r["subject"] for r in rows}
                assert set(subjects[n] for n in tokens) <= candidates
                assert subjects["applicant"] not in candidates
                assert portal.get(assignment, headers=user, params=params).status_code == 403
                missing = {**params, "key": "unknown"}
                assert portal.get(assignment, headers=tokens["first"], params=missing).status_code == 404
                assert (
                    portal.put(
                        assignment, headers=tokens["first"], json={**missing, "subject": None}
                    ).status_code
                    == 404
                )
                assert (
                    portal.get(
                        assignment,
                        headers=tokens["first"],
                        params={**params, "revision": card["revision"] + 1},
                    ).status_code
                    == 409
                )
            elif op == "assign":
                if step["stale"]:
                    params["revision"] -= 1
                response = portal.put(
                    assignment, headers=tokens["first"], json={**params, "subject": subjects.get(who)}
                )
                assert response.status_code == step["code"], response.text
            else:
                data = dict(revision=card["revision"], reason="確認")
                if kind == "publication":
                    response = portal.post(
                        url + "/publication-decisions",
                        headers=tokens[who],
                        json={**data, "approved": True},
                    )
                else:
                    response = portal.post(
                        "/api/requests/" + key, headers=tokens[who], json={**data, "action": "approve"}
                    )
                assert response.status_code == step["code"], response.text
            rows = portal.get(inbox, headers=tokens["second"]).raise_for_status().json()
            for person, token in tokens.items():
                state = portal.get("/api/notifications/count", headers=token).raise_for_status().json()
                expected = not step["done"] and step["assignee"] in ("", "none", person)
                assert state["actionable"] == int(expected), step
            if step["done"]:
                assert not any(r["id"] == key and r["tasks"] for r in rows)
            else:
                stage = rows[0]["tasks"][0]
                assert stage["project"] == "supply" and stage["subject"] == subjects.get(
                    step["assignee"]
                )
