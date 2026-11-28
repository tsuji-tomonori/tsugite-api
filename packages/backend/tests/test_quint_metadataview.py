"""メタデータの閲覧設定と所属変更を実際のAPIで再生する。"""

import pytest

from tests.support.catalog import headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("metadataview"))
def test_metadata_supervisor_visibility(portal, states):
    """部署の配下で兼務する人のプロジェクトだけを表示し、設定・所属・リーダー権限の解除を反映する。"""
    admin, supervisor = (headers(portal, user) for user in ("admin", "auditor"))
    base = "/api/workspace"

    def put(path, **body):
        portal.put(base + path, headers=admin, json=body).raise_for_status()

    put("/units/division", kind="department", name="業務部")
    put("/units/team", kind="department", name="業務課", parent="division")
    put("/units/joint", kind="project", name="共同調査")
    put("/memberships", subject="provider", unit_id="joint")
    put("/memberships", subject="consumer", unit_id="joint")
    for state in states:
        source = "department" if state["ruleActive"] else ""
        put("/metadata/project", label="プロジェクト", leader_field=source)
        put("/memberships", subject="auditor", unit_id="division", leader=state["groupLed"])
        put("/memberships", subject="provider", unit_id="team")
        if not state["memberLinked"]:
            portal.delete(
                base + "/memberships", headers=admin, params={"subject": "provider", "unit_id": "team"}
            ).raise_for_status()
        directory = portal.get(base, headers=supervisor).raise_for_status().json()
        assert ("joint" in {row["id"] for row in directory["units"]}) == state["visible"]
        linked = {row["subject"] for row in directory["memberships"] if row["unit_id"] == "joint"}
        assert linked == ({"provider"} if state["visible"] else set())
        assert "joint" not in directory["leads"] and "joint" not in directory["my_units"]
        assert portal.get(base + "/units/joint/usage", headers=supervisor).status_code == 403
