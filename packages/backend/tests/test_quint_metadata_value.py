"""Quintの個別属性公開条件を組織APIとDBの確定状態で再生する。"""

import json

import pytest
from sqlalchemy.orm import Session
from tsugite_db.models import DirectoryTree
from tsugite_db.session import engine

from tests.support.catalog import headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("metadata_value"))
def test_metadata_value_independent_visibility(portal, states):
    """同じ属性の別値、名簿、旧読取の遮断を操作列から検査する。"""
    admin, viewer = (headers(portal, name) for name in ("admin", "auditor"))
    base = "/api/workspace"

    def put(path, **body):
        return portal.put(base + path, headers=admin, json=body).raise_for_status()

    put("/metadata/area", label="担当領域", public_values=True)
    put("/metadata/company", label="所属会社")
    for key, kind in (("selected", "area"), ("sibling", "area"), ("vendor", "company")):
        put("/units/" + key, kind=kind, name=key)
    put("/memberships", subject="provider", unit_id="selected")
    previous_linked = False
    for state in states:
        put("/metadata/area", label="担当領域", public_values=state["defaultPublic"])
        selected = "leader:company" if state["selectedRule"] == "leader" else state["selectedRule"]
        put("/metadata/area", label="担当領域", value_id="selected", value_scope=selected)
        put("/memberships", subject="auditor", unit_id="vendor", leader=state["groupLed"])
        if state["memberLinked"]:
            put("/memberships", subject="provider", unit_id="vendor")
        elif previous_linked:
            portal.delete(
                base + "/memberships",
                headers=admin,
                params={"subject": "provider", "unit_id": "vendor"},
            ).raise_for_status()
        previous_linked = state["memberLinked"]
        directory = portal.get(base, headers=viewer).raise_for_status().json()
        ids = {row["id"] for row in directory["units"]}
        assert ("selected" in ids) == state["selectedVisible"]
        assert ("sibling" in ids) == state["siblingVisible"]
        assert (
            any(
                row["unit_id"] == "selected" and row["subject"] == "provider"
                for row in directory["memberships"]
            )
            == state["selectedRoster"]
        )
        assert "selected" not in directory["leads"] and "selected" not in directory["my_units"]
        with Session(engine()) as db:
            raw = json.loads(db.get(DirectoryTree, "metadata").units)["area"]
            assert raw["public_values"] == state["legacyPublic"]
