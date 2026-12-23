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


def test_individual_metadata_visibility_keeps_siblings_and_rosters_separate(portal):
    """個別値の名称公開を選択した値に限定し、名簿・既存権限・旧設定と分ける。"""
    admin, lead, provider, outsider = (
        headers(portal, name) for name in ("admin", "consumer", "provider", "auditor")
    )
    base = "/api/workspace"

    def put(path, **body):
        return portal.put(base + path, headers=admin, json=body)

    def read(auth):
        return portal.get(base, headers=auth).raise_for_status().json()

    def values(auth):
        return {unit["id"]: unit for unit in read(auth)["units"]}

    def memberships(auth, unit):
        return {row["subject"] for row in read(auth)["memberships"] if row["unit_id"] == unit}

    put("/metadata/role-area", label="担当領域", public_values=True).raise_for_status()
    put("/metadata/company", label="所属会社").raise_for_status()
    for unit, kind in (("warehouse", "role-area"), ("delivery", "role-area"), ("vendor", "company")):
        put("/units/" + unit, name=unit, kind=kind).raise_for_status()
    for subject, unit, leader in (
        ("consumer", "vendor", True),
        ("provider", "vendor", False),
        ("provider", "warehouse", False),
    ):
        put("/memberships", subject=subject, unit_id=unit, leader=leader).raise_for_status()
    before = portal.get("/api/me", headers=provider).json()
    selection = {"label": "担当領域", "value_id": "warehouse", "value_scope": "assigned"}
    assert portal.put(base + "/metadata/role-area", headers=provider, json=selection).status_code == 403
    assert (
        put("/metadata/role-area", label="担当領域", value_id="vendor", value_scope="all").status_code
        == 422
    )
    assert put("/metadata/role-area", label="担当領域", value_id="warehouse").status_code == 422
    result = put("/metadata/role-area", **selection).raise_for_status().json()
    assert result["public_values"] and result["value_scopes"] == {"warehouse": "assigned"}
    # 旧版は metadata の保存値の public_values/leader_field だけから公開を判断する。
    import json

    from sqlalchemy.orm import Session
    from tsugite_db.models import DirectoryTree
    from tsugite_db.session import engine

    with Session(engine()) as db:
        raw = json.loads(db.get(DirectoryTree, "metadata").units)["role-area"]
        assert raw["public_values"] is False and raw["leader_field"] == "", "[metadata-legacy-deny]"
        assert raw["value_default"] == {"public_values": True, "leader_field": ""}
    assert "warehouse" not in values(outsider) and "delivery" in values(outsider), (
        "[metadata-only-selected-private]"
    )
    assert "warehouse" in values(provider)
    assert memberships(outsider, "delivery") == set()
    for auth in (lead, provider, outsider):
        assert all("value_scopes" not in f for f in read(auth)["metadata_fields"]), (
            "[metadata-hidden-settings]"
        )
        assert all(
            "value_scopes" not in f
            for f in portal.get("/api/me", headers=auth).json()["metadata_fields"]
        )
    assert memberships(admin, "warehouse") == {"provider"}
    asset = (
        "/api/apis/"
        + portal.post("/api/apis", headers=provider, json=FORM).raise_for_status().json()["id"]
    )
    publish_asset(portal, asset, provider).raise_for_status()

    def audience(ids):
        revision = portal.get(asset, headers=provider).json()["revision"]
        return portal.put(
            asset + "/policy",
            headers=provider,
            params={"revision": revision},
            json={"visibility": "restricted", "metadata_values": ids},
        )

    assert audience(["warehouse"]).status_code == 422
    audience(["delivery"]).raise_for_status()
    # 他の項目に所属する担当者の関連閲覧も値単位に選択し、無関係な所属を開放しない。
    put("/metadata/role-area", **{**selection, "value_scope": "leader:company"}).raise_for_status()
    assert "warehouse" in values(lead) and memberships(lead, "warehouse") == {"provider"}
    assert "warehouse" not in values(outsider)
    put("/metadata/role-area", **{**selection, "value_scope": "all"}).raise_for_status()
    assert values(outsider)["warehouse"]["public_value"] is True
    assert memberships(outsider, "warehouse") == set()
    put("/metadata/role-area", label="担当領域", public_values=False).raise_for_status()
    assert "warehouse" in values(outsider) and "delivery" not in values(outsider)
    put("/metadata/role-area", **{**selection, "value_scope": "inherit"}).raise_for_status()
    assert "warehouse" not in values(outsider)
    after = portal.get("/api/me", headers=provider).json()
    assert all(
        after[name] == before[name] for name in ("projects", "owners", "leads", "admin", "metadata")
    )


def test_metadata_value_release_preserves_reads_and_regular_edit(portal, monkeypatch):
    """新しい範囲の書込停止中も、保存済み範囲の評価と項目名の通常変更を維持する。"""
    from app.core import scoped_release

    admin, user = (headers(portal, role) for role in ("admin", "consumer"))
    field = "/api/workspace/metadata/warehouse-area"
    initial = {"label": "倉庫区分", "public_values": False}
    portal.put(field, headers=admin, json=initial).raise_for_status()
    portal.put(
        "/api/workspace/units/synthetic-warehouse",
        headers=admin,
        json={"name": "合成倉庫", "kind": "warehouse-area"},
    ).raise_for_status()
    selection = {"value_id": "synthetic-warehouse", "value_scope": "all"}
    portal.put(field, headers=admin, json={**initial, **selection}).raise_for_status()
    monkeypatch.setattr(scoped_release, "local_demo", lambda: False)
    monkeypatch.delenv("TSUGITE_SCOPE_WRITE_FLOOR", raising=False)
    blocked = portal.put(field, headers=admin, json={**initial, **selection, "value_scope": "assigned"})
    assert blocked.status_code == 503
    assert (
        portal.get("/api/me", headers=admin).raise_for_status().json()["scoped_write_available"] is False
    )
    latest = portal.put(field, headers=admin, json={**initial, "label": "倉庫エリア"})
    assert latest.raise_for_status().json()["value_scopes"] == {"synthetic-warehouse": "all"}
    units = portal.get("/api/workspace", headers=user).raise_for_status().json()["units"]
    assert {unit["id"] for unit in units} >= {"synthetic-warehouse"}
