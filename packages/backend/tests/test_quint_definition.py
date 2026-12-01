"""形式仕様の保存結果を商品の登録・更新と保存済みのYAMLで確認する。"""

import json
from copy import deepcopy

import pytest
import yaml
from sqlalchemy.orm import Session
from tsugite_db.models import Asset
from tsugite_db.session import engine

from tests.support.catalog import FORM, SPEC, headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("definition"))
def test_definition_save(states, portal):
    """入力例が不正な登録・更新を拒否し、正常な入力は読込形式によらずYAMLとして保存する。"""
    owner = headers(portal, "provider")
    saved = None
    key = None
    revision = 0
    for step in states[1:]:
        spec = deepcopy(SPEC)
        param = {"name": "limit", "in": "query", "schema": {"type": "integer", "minimum": 0}}
        if step["example"] != "missing":
            param["example"] = (0 if step["source"] == "json" else 1) if step["accepted"] else -1
        spec["paths"]["/items"]["get"]["parameters"] = [param]
        source = json.dumps(spec) if step["source"] == "json" else yaml.safe_dump(spec)
        preview = portal.post("/api/definition-preview", headers=owner, json={"source": source})
        form = {**FORM, "spec": spec}
        result = (
            portal.put(f"/api/apis/{key}", headers=owner, params={"revision": revision}, json=form)
            if key
            else portal.post("/api/apis", headers=owner, json=form)
        )
        if step["accepted"]:
            assert preview.json()["converted"] == (step["source"] == "json")
            assert yaml.safe_load(preview.json()["yaml_text"]) == spec
            row = result.raise_for_status().json()
            key, revision, saved = row["id"], row["revision"], spec
        else:
            assert result.status_code == preview.status_code == 422
            assert "GET /items / query / limit" in preview.json()["detail"] == result.json()["detail"]
        with Session(engine()) as db:
            rows = db.query(Asset).all()
            if step["stored"] == "":
                assert rows == []
            else:
                assert len(rows) == 1 and rows[0].spec.startswith("openapi:")
                assert yaml.safe_load(rows[0].spec) == saved
                detail = portal.get(f"/api/apis/{key}", headers=owner).raise_for_status().json()
                assert detail["yaml_text"] == rows[0].spec and detail["spec"] == saved
