"""属性の登録と利用者への割り当て、表示範囲を検証する。"""

from tests.support.catalog import FORM, headers, publish_asset


def test_metadata_groups_and_visibility(portal):
    """任意属性は所属単位で閲覧でき、グループのリーダーや役職を業務権限に引き継がない。"""
    admin, user, other = (headers(portal, p) for p in ("admin", "consumer", "provider"))
    field = "/api/workspace/metadata/company"
    values = "/api/workspace/units/"
    assign = "/api/workspace/memberships"
    definition = {"label": "所属会社"}
    assert portal.put(field, headers=user, json=definition).status_code == 403
    assert (
        portal.put("/api/workspace/metadata/project", headers=admin, json=definition).status_code == 409
    )
    assert (
        portal.put(values + "acme", headers=admin, json={"name": "A社", "kind": "company"}).status_code
        == 422
    )
    portal.put(field, headers=admin, json=definition).raise_for_status()
    for key, parent in [("acme", ""), ("acme-sub", "acme"), ("another", "")]:
        portal.put(
            values + key, headers=admin, json={"kind": "company", "name": key, "parent": parent}
        ).raise_for_status()
    assert (
        portal.put(
            values + "acme", headers=admin, json={"kind": "company", "name": "A社", "parent": "acme-sub"}
        ).status_code
        == 422
    )
    assert (
        portal.put(
            values + "p", headers=admin, json={"kind": "project", "name": "p", "parent": "acme"}
        ).status_code
        == 422
    )
    for subject, key, lead in [("consumer", "acme", True), ("provider", "acme-sub", False)]:
        portal.put(
            assign,
            headers=admin,
            json={"subject": subject, "unit_id": key, "leader": lead, "title": "主任"},
        ).raise_for_status()
    me = portal.get("/api/me", headers=user).json()
    assert me["metadata"] == {"company": ["acme"], "project": ["finance"]}
    assert me["projects"] == ["finance"] and not me["titles"] and not me["leads"]
    workspace = portal.get("/api/workspace", headers=user).json()
    assert {r["subject"] for r in workspace["memberships"] if r["unit_id"] == "acme-sub"} == {"provider"}
    assert not any(u["id"] == "another" for u in workspace["units"])
    assert not workspace["leads"]
    assert portal.get(values + "acme/usage", headers=user).status_code == 403
    assert portal.get("/api/access-logs?scope=audit", headers=user).status_code == 403
    peer_view = portal.get("/api/workspace", headers=other).json()
    assert all(r["subject"] != "consumer" for r in peer_view["memberships"])
    portal.put(field, headers=admin, json={"label": "会社", "public_values": True}).raise_for_status()
    peer_view = portal.get("/api/workspace", headers=other).json()
    assert any(u["id"] == "another" for u in peer_view["units"])
    assert all(r["subject"] != "consumer" for r in peer_view["memberships"])
    portal.delete(
        assign, headers=admin, params={"subject": "consumer", "unit_id": "acme"}
    ).raise_for_status()
    assert portal.get("/api/me", headers=user).json()["metadata"] == {"project": ["finance"]}


def test_metadata_audience_and_transfer(portal):
    """限定公開の任意属性条件を移管時に引き継ぎ、所属を解除すると閲覧できなくなる。"""
    admin, owner, user = (headers(portal, p) for p in ("admin", "provider", "consumer"))
    field = "/api/workspace/metadata/employment"
    portal.put(
        field, headers=admin, json={"label": "雇用区分", "public_values": True}
    ).raise_for_status()
    values = "/api/workspace/units/"
    for key in ["staff", "permanent"]:
        portal.put(
            values + key, headers=admin, json={"kind": "employment", "name": key}
        ).raise_for_status()
    asset = (
        "/api/apis/" + portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    )
    publish_asset(portal, asset, owner).raise_for_status()

    def policy(data):
        revision = portal.get(asset, headers=owner).json()["revision"]
        return portal.put(asset + "/policy", params={"revision": revision}, headers=owner, json=data)

    assert policy({"metadata_values": ["missing"]}).status_code == 422
    policy({"visibility": "restricted", "metadata_values": ["staff"]}).raise_for_status()
    # 従来のクライアントが既存の項目だけを送信しても属性条件を維持する。
    policy({"visibility": "restricted"}).raise_for_status()
    assert portal.get(asset, headers=user).status_code == 404
    assign = "/api/workspace/memberships"
    portal.put(
        assign, headers=admin, json={"subject": "consumer", "unit_id": "staff"}
    ).raise_for_status()
    assert portal.get(asset, headers=user).status_code == 200
    portal.post(
        values + "staff/transfer", headers=admin, json={"destination": "permanent"}
    ).raise_for_status()
    assert portal.get(asset + "/policy", headers=owner).json()["metadata_values"] == ["permanent"]
    assert portal.get(asset, headers=user).status_code == 200
    portal.delete(
        assign, headers=admin, params={"subject": "consumer", "unit_id": "permanent"}
    ).raise_for_status()
    assert portal.get(asset, headers=user).status_code == 404


def test_configurable_visibility_fields(portal):
    """任意項目のリーダーを指定でき、非公開の親や無関係なメンバーの兼務先を開示しない。"""
    admin, lead, outsider = (headers(portal, name) for name in ("admin", "consumer", "auditor"))
    base = "/api/workspace"

    def put(path, **body):
        return portal.put(base + path, json=body, headers=admin)

    def values(actor):
        return {u["id"]: u for u in portal.get(base, headers=actor).raise_for_status().json()["units"]}

    put("/metadata/company", label="所属会社").raise_for_status()
    put("/metadata/team-role", label="担当分野", leader_field="company").raise_for_status()
    put("/units/vendor", kind="company", name="委託先").raise_for_status()
    put("/units/design", kind="team-role", name="設計").raise_for_status()
    for subject, key, leader in (
        ("consumer", "vendor", True),
        ("provider", "vendor", False),
        ("provider", "design", False),
    ):
        put("/memberships", subject=subject, unit_id=key, leader=leader).raise_for_status()
    assert "design" in values(lead) and "design" not in values(outsider)
    assert put("/metadata/team-role", label="担当", leader_field="missing").status_code == 422
    invalid = put("/metadata/team-role", label="担当", public_values=True, leader_field="company")
    assert invalid.status_code == 422
    retained = put("/metadata/team-role", label="担当").raise_for_status().json()
    assert retained["leader_field"] == "company"
    put("/metadata/team-role", label="担当", leader_field="department").raise_for_status()
    assert "design" not in values(lead)
    put("/units/hidden-parent", kind="department", name="非公開部署").raise_for_status()
    put("/units/announced", kind="project", name="公開案件", parent="hidden-parent").raise_for_status()
    put("/metadata/department", label="部署", public_values=False).raise_for_status()
    put("/metadata/project", label="プロジェクト", public_values=True).raise_for_status()
    visible = values(outsider)
    assert "hidden-parent" not in visible and visible["announced"]["parent"] == ""
    assert "announced" not in portal.get("/api/me", headers=outsider).json()["projects"]
