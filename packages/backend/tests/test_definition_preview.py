"""商品編集画面と登録処理で同じ定義の検証結果を確認する。"""

import json
from copy import deepcopy

import yaml

from tests.support.catalog import FORM, SPEC, headers


def test_definition_preview(portal):
    """対応する各版のJSONをYAMLに変換し、構文・必須属性・型・参照のエラー箇所を返す。"""
    owner = headers(portal, "provider")

    def preview(source, **extra):
        return portal.post("/api/definition-preview", headers=owner, json={"source": source, **extra})

    for version in ("3.0.3", "3.1.1", "3.2.0"):
        spec = {**SPEC, "openapi": version, "x-example": ["yes", "1e3", "日本語", 0.5, False, None]}
        result = preview(json.dumps(spec)).raise_for_status().json()
        assert result["converted"] and result["spec"] == spec
        assert yaml.safe_load(result["yaml_text"]) == spec
        reread = preview(result["yaml_text"]).raise_for_status().json()
        assert reread == {**result, "converted": False}
    assert preview("openapi: [\n").status_code == 422
    assert "2行1列" in preview("openapi: [\n").json()["detail"]
    assert "重複" in preview("info: a\ninfo: b").json()["detail"]
    assert "重複" in preview('{"info":1,"info":2}').json()["detail"]
    assert "JSONの1行" in preview("{bad}", json_file=True).json()["detail"]
    assert "#/openapi" in preview('{"swagger":"2.0"}').json()["detail"]
    assert "500KB" in preview("在" * 170000).json()["detail"]
    invalid = deepcopy(SPEC)
    del invalid["info"]["version"]
    assert "#/info：必須項目 'version'" in preview(json.dumps(invalid)).json()["detail"]
    for version in ("3.0.3", "3.1.1", "3.2.0"):
        broken = {**SPEC, "openapi": version, "components": {"schemas": {"Stock": {"type": "invalid"}}}}
        assert "#/components/schemas/Stock" in preview(json.dumps(broken)).json()["detail"]
    for ref in ("#/components/schemas/Missing", "https://example.invalid/schema"):
        invalid = {**SPEC, "components": {"schemas": {"Item": {"$ref": ref}}}}
        result = preview(json.dumps(invalid))
        assert result.status_code == 422 and "#/components/schemas/Item/$ref" in result.json()["detail"]
        saved = portal.post("/api/apis", headers=owner, json={**FORM, "spec": invalid})
        assert saved.status_code == 422 and saved.json()["detail"] == result.json()["detail"]
    assert (
        portal.post(
            "/api/definition-preview", headers=headers(portal, "auditor"), json={"source": "{}"}
        ).status_code
        == 403
    )


def test_detail_reads_both_storage_formats(portal):
    """旧形式・新形式の保存行を同じ商品として読み出し、編集・保存用のYAMLを返す。"""
    from sqlalchemy.orm import Session
    from tsugite_db.models import Asset
    from tsugite_db.session import engine

    owner = headers(portal, "provider")
    key = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()["id"]
    for source in (json.dumps(SPEC), yaml.safe_dump(SPEC, sort_keys=False, allow_unicode=True)):
        with Session(engine()) as db, db.begin():
            db.get_one(Asset, key).spec = source
        detail = portal.get("/api/apis/" + key, headers=owner).raise_for_status().json()
        assert detail["spec"] == SPEC
        assert detail["yaml_text"].startswith("openapi:") and yaml.safe_load(detail["yaml_text"]) == SPEC
