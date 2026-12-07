"""掲載内容と未保存の承認フローの試行を実際の更新・申請と照合する。"""

from copy import deepcopy
from unittest.mock import Mock

from app.core.change_preview import definition_changes
from botocore.exceptions import BotoCoreError
from sqlalchemy import func, select
from tsugite_db.models import Access, Asset, Event
from tsugite_db.session import engine

from tests.support.catalog import FORM, approved, headers


def test_preview_listing_change(portal):
    """利用権と審査中申請を別環境に置き、プレビューの件数が保存時の終了範囲と一致する。"""
    owner, user = headers(portal, "provider"), headers(portal, "consumer")
    _, url, _ = approved(portal, owner, user)
    portal.post(
        url + "/requests",
        headers=user,
        json={"project": "finance", "environment": "production", "reason": "比較"},
    ).raise_for_status()
    rev = portal.get(url, headers=owner).json()["revision"]
    path = url + "/change-preview"
    params = {"revision": rev}
    data = {**FORM, "offers": {"production": {"route": "provider"}}}
    assert (
        portal.post(
            "/api/apis/missing/change-preview", headers=owner, params=params, json=data
        ).status_code
        == 404
    )
    assert portal.post(path, headers=user, params=params, json=data).status_code == 403
    assert portal.post(path, headers=owner, params={"revision": rev + 1}, json=data).status_code == 409
    before = portal.post(path, headers=owner, params=params, json=data).raise_for_status().json()
    assert before["environments"] == {
        "production": {"approved": 0, "pending": 1},
        "sandbox": {"approved": 0, "pending": 0},
    }
    assert not before["definition_changed"]
    updated = deepcopy(data)
    updated["spec"]["paths"]["/items"]["get"]["parameters"] = [
        {"in": "query", "name": "sku", "required": True, "schema": {"type": "string"}, "example": "A"}
    ]
    impact = portal.post(path, headers=owner, params=params, json=updated).raise_for_status().json()
    assert impact["environments"]["sandbox"] == {"approved": 1, "pending": 0}
    assert impact["changed"] == ["GET /items"] and impact["warnings"] == [
        "GET /items の必須入力追加：query.sku"
    ]
    assert portal.get(url, headers=owner).json()["published"]
    portal.put(url, headers=owner, params=params, json=data).raise_for_status()
    remaining = portal.get(url, headers=owner).json()["access_counts"]
    assert remaining == {"sandbox": {"approved": 1}}


def test_required_body_reference():
    """共有スキーマの必須化と操作の削除が該当操作に表示され、再帰参照は終了する。"""
    old = deepcopy(FORM["spec"])
    schema = {
        "type": "object",
        "properties": {"next": {"$ref": "#/components/schemas/Item"}, "sku": {"type": "string"}},
    }
    old["components"] = {"schemas": {"Item": schema}}
    old["paths"]["/items"]["post"] = {
        "requestBody": {
            "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Item"}}}
        }
    }
    new = deepcopy(old)
    new["components"]["schemas"]["Item"]["required"] = ["sku"]
    del new["paths"]["/items"]["get"]
    diff = definition_changes(old, new)
    assert diff["removed"] == ["GET /items"]
    assert diff["warnings"] == ["GET /items の削除", "POST /items の必須入力追加：application/json.sku"]


def test_trial_review_flow(portal, monkeypatch):
    """分岐と自己承認除外を実申請に照合し、試行が商品・利用申請・業務監査を書き換えないことを確認する。"""
    admin, owner = headers(portal, "admin"), headers(portal, "provider")
    nodes = [
        {"reviewer": "person/provider", "after": []},
        {"reviewer": "admin", "after": [], "when": {"field": "environment", "value": "production"}},
        {"reviewer": "member/supply", "after": [0, 1]},
    ]
    scenario = dict(
        flow=nodes,
        publication=True,
        owner="supply",
        applicant="provider",
        department="",
        project="supply",
        environment="sandbox",
    )
    path = "/api/review-flow-trial"

    def counts():
        with engine().connect() as connection:
            return [
                connection.scalar(select(func.count()).select_from(model))
                for model in (Access, Asset, Event)
            ]

    before = counts()
    assert portal.post(path, headers=owner, json=scenario).status_code == 403
    result = portal.post(path, headers=admin, json=scenario).raise_for_status().json()
    assert [s["state"] for s in result] == ["ready", "skipped", "waiting"]
    assert not any(s["recipients"] or s["undisclosed"] for s in result)
    assert counts() == before
    scenario["environment"] = "production"
    trial = portal.post(path, headers=admin, json=scenario).raise_for_status().json()
    assert trial[1]["state"] == "ready" and trial[1]["recipients"] == ["admin"]
    portal.put("/api/publication-policy", headers=admin, json={"flow": nodes}).raise_for_status()
    asset = portal.post("/api/apis", headers=owner, json=FORM).raise_for_status().json()
    url = "/api/apis/" + asset["id"]
    portal.put(url + "/publication", params={"published": True}, headers=owner).raise_for_status()
    states = portal.get(url, headers=owner).json()["publication_nodes"]
    assert [s["state"] for s in states] == [s["state"] for s in trial]
    provider_trial = (
        portal.post(path, headers=owner, json={**scenario, "publication": False})
        .raise_for_status()
        .json()
    )
    assert provider_trial[1] == {"state": "ready", "recipients": [], "undisclosed": 1}
    monkeypatch.setattr(
        "app.apis.provider.flow_trial.federated_members", Mock(side_effect=BotoCoreError())
    )
    failed = portal.post(path, headers=admin, json=scenario)
    assert failed.status_code == 503 and "承認候補の所属" in failed.json()["detail"]


def test_schema_contract_direction():
    """同じ参照のenum縮小は入力だけに警告し、応答の必須保証消失と成功応答削除も示す。"""
    old = deepcopy(FORM["spec"])
    schema = {"type": "object", "required": ["sku"], "properties": {"sku": {"enum": ["A", "B"]}}}
    old["components"] = {"schemas": {"Item": schema}}
    body = {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/Item"}}}}
    op = old["paths"]["/items"]["get"]
    op["requestBody"] = body
    op["responses"] = {"200": body, "204": {"description": "空"}}
    new = deepcopy(old)
    item = new["components"]["schemas"]["Item"]
    item.pop("required")
    item["properties"]["sku"]["enum"] = ["A"]
    item["properties"]["name"] = {"type": "string"}
    del new["paths"]["/items"]["get"]["responses"]["204"]
    assert definition_changes(old, new)["warnings"] == [
        "GET /items の入力enumの縮小：application/json.sku",
        "GET /items の必須応答項目の保証終了：応答200.application/json.sku",
        "GET /items の成功応答削除：204",
    ]
    assert definition_changes(new, old)["warnings"] == [
        "GET /items の必須入力追加：application/json.sku",
        "GET /items の応答enumの拡大：応答200.application/json.sku",
    ]
    item["properties"]["sku"] = {"oneOf": [{"type": "string"}]}
    assert (
        "GET /items の要確認：application/json.sku（oneOf）" in definition_changes(old, new)["warnings"]
    )
    item["properties"]["sku"] = {"$ref": "#/components/schemas/Missing"}
    assert any("参照またはスキーマ" in line for line in definition_changes(old, new)["warnings"])


def test_contract_review_for_changed_body_and_unresolved_inputs():
    """本体や項目の必須化、配列の型縮小、形式の廃止と解決不能な参照を別々に示す。"""
    old = deepcopy(FORM["spec"])
    op = old["paths"]["/items"]["get"]
    op["requestBody"] = {
        "content": {
            "application/json": {
                "schema": {"type": "array", "items": {"type": "string", "nullable": True}}
            },
            "text/plain": {"schema": {"type": "string"}},
        }
    }
    op["parameters"] = [{"in": "query", "name": "term", "schema": {"type": "number"}}]
    op["responses"]["400"] = {"description": "入力エラー"}
    new = deepcopy(old)
    newer = new["paths"]["/items"]["get"]
    newer["requestBody"]["required"] = True
    del newer["requestBody"]["content"]["text/plain"]
    newer["requestBody"]["content"]["application/json"]["schema"]["items"] = {"type": "string"}
    newer["parameters"][0].update(required=True, schema={"type": "integer"})
    newer["parameters"].extend([{"$ref": "#/components/unknown"}, {"description": "名前のない入力"}])
    warnings = definition_changes(old, new)["warnings"]
    assert set(warnings) == {
        "GET /items の要確認：パラメーター参照",
        "GET /items の必須入力追加：query.term",
        "GET /items の型変更：query.term",
        "GET /items の必須入力追加：本文",
        "GET /items のメディア型削除：text/plain",
        "GET /items の型変更：application/json[]",
    }
    for reference in (
        {"$ref": "#/missing"},
        {"$ref": "#/components/loop"},
        {"$ref": "#/components/schema", "oneOf": []},
    ):
        newer["requestBody"] = reference
        new["components"] = {"loop": {"$ref": "#/components/loop"}, "schema": {}}
        assert (
            "GET /items の要確認：本文（参照を解決できません）"
            in definition_changes(old, new)["warnings"]
        )
