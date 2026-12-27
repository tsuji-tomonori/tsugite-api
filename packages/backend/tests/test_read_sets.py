"""同じDBに別人と別環境のデータを置き、一覧で許された全行・全列と重複数を照合する。"""

from packages.backend.tests.test_org_access import setup_people
from packages.backend.tests.test_quint_grants import publish
from tests.support.catalog import headers


def test_grant_read_sets(portal, monkeypatch):
    """提供者・申請者・リーダー・別部署の利用権について共有と個人、承認待ちと取消を混ぜずに返す。"""
    _, people = setup_people(portal, monkeypatch)
    owner = headers(portal, "provider")
    user, lead, outside = (people[k] for k in ("applicant", "approver", "neighbor"))
    asset, url = publish(portal, owner)
    other, other_url = publish(portal, owner, slug="other-inventory", name="別の在庫")

    def submit(endpoint, actor, personal, environment, approve):
        form = dict(project="field", personal=personal, environment=environment, reason="棚卸し")
        grant = portal.post(endpoint + "/requests", headers=actor, json=form).raise_for_status().json()
        if approve:
            portal.post(
                "/api/requests/" + grant["id"],
                headers=owner,
                json=dict(action="approve", revision=1, reason="確認済み"),
            ).raise_for_status()
        return grant["id"]

    shared = submit(url, user, False, "sandbox", True)
    mine = submit(url, user, True, "sandbox", True)
    theirs = submit(url, lead, True, "sandbox", True)
    waiting = submit(url, user, False, "production", False)
    second = submit(other_url, lead, False, "production", True)
    expected = {
        shared: (asset, "sandbox", None, "applicant", "approved", 2),
        mine: (asset, "sandbox", "applicant", "applicant", "approved", 2),
        theirs: (asset, "sandbox", "approver", "approver", "approved", 2),
        waiting: (asset, "production", None, "applicant", "pending", 1),
        second: (other, "production", None, "approver", "approved", 2),
    }

    def visible(actor, ids, **filters):
        result = portal.get("/api/requests", headers=actor, params=filters).raise_for_status().json()
        assert sorted(r["id"] for r in result) == sorted(ids), "[grant-visibility]"
        for row in result:
            assert set(row) == set(
                "id asset_id project environment reason subject applicant asset_name decision_reason application stage status revision tasks reviewable".split()
            ), "[grant-projection]"
            values = tuple(
                row[k] for k in ("asset_id", "environment", "subject", "applicant", "status", "revision")
            )
            assert values == expected[row["id"]], "[grant-state]"
            assert row["project"] == "field" and row["reason"] == "棚卸し"
            assert (
                row["decision_reason"]
                == {"pending": None, "approved": "確認済み", "revoked": "終了"}[row["status"]]
            )

    def managed(actor, ids):
        result = portal.get("/api/managed-grants", headers=actor).raise_for_status().json()
        assert sorted(r["id"] for r in result) == sorted(ids), "[managed-visibility]"
        for row in result:
            key = row["id"]
            product, env, subject, _, _, revision = expected[key]
            assert row == dict(
                id=key,
                revision=revision,
                asset_name="在庫" if product == asset else "別の在庫",
                project="field",
                project_name="field",
                environment=env,
                subject=subject,
                holder_name=subject,
            ), "[managed-projection]"

    visible(user, [shared, mine, waiting, second])
    visible(lead, [shared, theirs, waiting, second])
    visible(user, [shared, mine, waiting], asset_id=asset)
    visible(outside, [])
    visible(owner, expected, incoming=True)
    managed(user, [])
    managed(outside, [])
    for actor in (owner, lead):
        managed(actor, [shared, mine, theirs, second])
    portal.post(
        "/api/requests/" + shared, headers=owner, json=dict(action="revoke", revision=2, reason="終了")
    ).raise_for_status()
    expected[shared] = (asset, "sandbox", None, "applicant", "revoked", 3)
    visible(user, [shared, mine, waiting, second])
    for actor in (owner, lead):
        managed(actor, [mine, theirs, second])


def test_key_and_mailbox_read_sets(portal, monkeypatch):
    """同じプロジェクトの個人キーと共有キー、別部署への通知を含めて開示列・行・本人別の未読数を照合する。"""
    admin, people = setup_people(portal, monkeypatch)
    user, lead, outside = (people[k] for k in ("applicant", "approver", "neighbor"))

    def issue(actor, creator, name, kind):
        form = dict(project="field", name=name, kind=kind, api_ids=[])
        key = portal.post("/api/keys", headers=actor, json=form).raise_for_status().json()["id"]
        return {
            **form,
            "creator": creator,
            "id": key,
            "revoked": False,
            "mode": "legacy",
            "can_portal_exchange": True,
        }

    personal = issue(user, "applicant", "個人用", "personal")
    shared = issue(user, "applicant", "共有用", "shared")
    other = issue(lead, "approver", "部署長用", "personal")
    for actor, expected in (
        (user, [personal, shared]),
        (lead, [shared, other]),
        (outside, []),
        (admin, [personal, shared, other]),
    ):
        result = portal.get("/api/keys", headers=actor).raise_for_status().json()
        assert result == sorted(expected, key=lambda row: row["name"]), "[key-projection]"

    messages = []
    for project in ("field", "finance", "*"):
        form = dict(project=project, title=f"連絡先 {project}", body="稼働日の変更")
        key = portal.post("/api/notifications", headers=admin, json=form).raise_for_status().json()["id"]
        messages.append({**form, "id": key})

    def inbox(actor, expected, read=()):
        response = portal.get("/api/notifications", headers=actor).raise_for_status().json()
        badge = portal.get("/api/notifications/count", headers=actor).raise_for_status().json()
        assert response["total"] == len(expected) and len(response["items"]) == len(expected), (
            "[mailbox-size]"
        )
        assert response["unread"] == badge["unread"] == len(expected) - len(read), "[mailbox-read]"
        for row, message in zip(response["items"], expected, strict=True):
            assert row.pop("at")
            assert row == {**message, "sender": "admin", "unread": message["id"] not in read}, (
                "[mailbox-fields]"
            )

    project, _, all_users = messages
    inbox(outside, [all_users])
    inbox(user, [all_users, project])
    portal.put("/api/notifications/" + project["id"] + "/read", headers=user).raise_for_status()
    inbox(user, [all_users, project], [project["id"]])
    inbox(lead, [all_users, project])
