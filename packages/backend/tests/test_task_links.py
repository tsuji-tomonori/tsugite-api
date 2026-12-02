"""共有タスクの申請回、段階、受信者ごとの閲覧範囲を検証する。"""

import pytest

from tests.support.catalog import FORM, headers, publish_asset


def test_shared_task_visibility(portal):
    """同じリンクを本人と担当者が開け、第三者と存在しないキーには同じ404を返す。"""
    user, owner, admin = (headers(portal, role) for role in ("consumer", "provider", "admin"))
    key = "1" * 32
    path = "/api/tasks/INQ-" + key
    portal.post(
        "/api/inquiries", headers=user, json={"inquiry_id": key, "question": "共有する質問"}
    ).raise_for_status()
    for actor in (user, admin):
        assert portal.get(path, headers=actor).raise_for_status().json()["question"] == "共有する質問"
    hidden = portal.get(path, headers=owner)
    missing = portal.get("/api/tasks/INQ-missing", headers=owner)
    assert hidden.status_code == missing.status_code == 404
    assert hidden.json()["detail"] == missing.json()["detail"]


@pytest.mark.parametrize(
    "personal",
    [
        pytest.param(
            False, id="project", marks=pytest.mark.case_detail("プロジェクトの申請を再提出する。")
        ),
        pytest.param(True, id="personal", marks=pytest.mark.case_detail("個人の申請を再提出する。")),
    ],
)
def test_shared_review_lifecycle(portal, personal):
    """再申請の同じ段階を別キーで開き、以前のリンクでは本人が確定した判断だけを表示する。"""
    owner, admin, user = (headers(portal, role) for role in ("provider", "admin", "consumer"))
    asset = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + asset["id"]
    portal.put(url + "/publication?published=true", headers=owner).raise_for_status()
    (review,) = portal.get("/api/publication-requests", headers=admin).raise_for_status().json()
    path = "/api/tasks/REV-" + review["tasks"][0]["task_id"]
    source = {"source": "publication/" + asset["id"]}
    assert (
        portal.get(path, params=source, headers=admin).raise_for_status().json()["name"] == asset["name"]
    )
    assert portal.get(path, params=source, headers=user).status_code == 404
    portal.post(
        url + "/publication-decisions",
        headers=admin,
        json={"approved": False, "revision": review["revision"], "reason": "差し戻し"},
    ).raise_for_status()
    publish_asset(portal, url, owner).raise_for_status()
    assert (
        "差し戻し" in portal.get(path, params=source, headers=admin).raise_for_status().json()["detail"]
    )
    assert portal.get(path, params=source, headers=owner).status_code == 404
    assert portal.get(url, headers=owner).raise_for_status().json()["published"]
    application = {"environment": "sandbox", "project": "finance", "personal": personal}
    grant = (
        portal.post(
            url + "/requests",
            headers=user,
            json={**application, "reason": "照会"},
        )
        .raise_for_status()
        .json()
    )
    (pending,) = portal.get("/api/requests?incoming=true", headers=owner).raise_for_status().json()
    key = pending["tasks"][0]["task_id"]
    path = "/api/tasks/REV-" + key
    source = {"source": "access/" + grant["id"]}
    assert portal.get(path, params=source, headers=owner).raise_for_status().json()["id"] == grant["id"]
    assert portal.get(path, params=source, headers=user).status_code == 404
    portal.post(
        "/api/requests/" + grant["id"],
        headers=owner,
        json={"action": "reject", "revision": pending["revision"], "reason": "確認待ち"},
    ).raise_for_status()
    portal.post(
        url + "/requests",
        headers=user,
        json={**application, "reason": "再提出"},
    ).raise_for_status()
    (again,) = portal.get("/api/requests?incoming=true", headers=owner).raise_for_status().json()
    assert again["tasks"][0]["task_id"] != key
    assert (
        portal.get(path, params=source, headers=owner).raise_for_status().json()["detail"] == "確認待ち"
    )
