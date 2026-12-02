"""分類辞書と商品タグの変更を公開・検索APIで再生する。"""

import json

import pytest

from tests.support.catalog import FORM, headers
from tests.support.quint import histories


@pytest.mark.parametrize("states", histories("producttags"))
def test_publication_tag_search(states, portal):
    """最終承認で複数分類し、辞書変更後の再分類と手動指定を検索結果まで検証する。"""
    owner, admin, reader = (headers(portal, role) for role in ("provider", "admin", "consumer"))
    form = {
        **FORM,
        "spec": {
            **FORM["spec"],
            "paths": {
                "/shipments": {
                    "get": {"summary": "送り状を作成", "responses": {"200": {"description": "OK"}}}
                }
            },
        },
    }
    row = portal.post("/api/apis", headers=owner, json=form).raise_for_status().json()
    url = "/api/apis/" + row["id"]
    for state in states:
        op = state["op"]
        if op in {"submit", "withdraw"}:
            row = (
                portal.put(url + "/publication", headers=owner, params={"published": op == "submit"})
                .raise_for_status()
                .json()
            )
        elif op == "approve":
            row = (
                portal.post(
                    url + "/publication-decisions",
                    headers=admin,
                    json={"approved": True, "revision": row["revision"], "reason": "確認済み"},
                )
                .raise_for_status()
                .json()
            )
        elif op == "preview":
            expected = set(state["dictionary"]["#set"])
            payload = {
                "name": form["name"],
                "summary": form["summary"],
                "source": json.dumps(form["spec"]),
            }
            result = (
                portal.post("/api/tag-preview", headers=owner, json=payload).raise_for_status().json()
            )
            assert set(result["tags"]) == expected
            saved = portal.get(url, headers=owner).raise_for_status().json()
            assert saved["revision"] == row["revision"] and saved["tags"] == row["tags"]
        elif op == "configure":
            portal.put(
                "/api/workspace/product-tags",
                headers=admin,
                json={"revision": 0, "definitions": {"荷物": "送り状 配送"}},
            ).raise_for_status()
        elif op == "restrict":
            settings = portal.get("/api/workspace", headers=admin).json()["product_tags"]
            settings["allow_custom"] = False
            portal.put("/api/workspace/product-tags", headers=admin, json=settings).raise_for_status()
            policy = portal.get("/api/workspace", headers=owner).json()["product_tags"]
            assert policy["allow_custom"] == state["allowCustom"]
        elif op == "refuse":
            body = {**form, "tags": ["手動", "未登録"]}
            assert (
                portal.post("/api/apis", headers=owner, json={**body, "slug": "other"}).status_code
                == 422
            )
            assert (
                portal.put(
                    url, headers=owner, params={"revision": row["revision"]}, json=body
                ).status_code
                == 422
            )
            row = portal.get(url, headers=owner).raise_for_status().json()
        elif op == "edit":
            row = (
                portal.put(
                    url,
                    headers=owner,
                    params={"revision": row["revision"]},
                    json={**form, "tags": ["手動"]},
                )
                .raise_for_status()
                .json()
            )
        labels = set(state["labels"]["#set"])
        assert set(row["tags"]) == labels
        for label in ("在庫", "配送", "荷物", "手動"):
            page = (
                portal.get("/api/catalog-page", headers=reader, params={"tag": label})
                .raise_for_status()
                .json()
            )
            assert page["total"] == int(state["phase"] == "live" and label in labels)
