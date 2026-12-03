"""公開YAMLを基準に商品ごとの各応答を照合する。"""

import sqlite3
from unittest.mock import Mock

import pytest
import yaml
from fastapi.testclient import TestClient
from sample_api.core.database import SampleDatabase
from sample_api.main import PRODUCTS, app

from packages.tools.design.sample_openapi import OUTPUT
from tests.support.http_contract import Contract, validation_request


@pytest.mark.parametrize(
    "slug",
    [
        pytest.param(
            slug, id=slug, marks=pytest.mark.case_detail(f"商品「{product.title}」の公開契約を照合する")
        )
        for slug, product in PRODUCTS.items()
    ],
)
def test_product_http_contract(slug, monkeypatch):
    """掲載中の商品の各操作で、正常・入力不正・該当なし・DB障害の実応答を公開仕様と照合する。"""
    contract = Contract(yaml.safe_load((OUTPUT / f"{slug}.yaml").read_text()))
    paths = contract.document["paths"]
    base = "/" + slug
    with TestClient(app, raise_server_exceptions=False) as client:
        for path, methods in paths.items():
            for method, operation in methods.items():
                params = operation.get("parameters", [])
                url = base + path.format(
                    **{p["name"]: p["example"] for p in params if p["in"] == "path"}
                )
                args = {"params": {p["name"]: p["example"] for p in params if p["in"] == "query"}}
                if "requestBody" in operation:
                    media = operation["requestBody"]["content"]["application/json"]
                    args["json"] = next(iter(media["examples"].values()))["value"]
                response = client.request(method, url, **args)
                assert response.status_code == 200, (slug, method, path)
                contract.check(path, method, response)
                if "404" in operation["responses"]:
                    params = {p["name"]: "UNKNOWN" for p in operation.get("parameters", [])}
                    missing = base + path.format(**params)
                    query = {"on_or_after": "2099-01-01"} if path == "/calendar/next" else {}
                    response = client.request(method, missing, params=query)
                    assert response.status_code == 404, (slug, path)
                    contract.check(path, method, response)
                if "422" in operation["responses"]:
                    invalid, kwargs = validation_request(path, operation)
                    response = client.request(method, base + invalid, **kwargs)
                    assert response.status_code == 422, (slug, path)
                    contract.check(path, method, response)
                with monkeypatch.context() as patch:
                    failed_db = Mock()
                    failed_db.execute.side_effect = sqlite3.OperationalError("テスト用のDB障害")
                    patch.setattr(SampleDatabase, "connection", property(lambda self: failed_db))
                    response = client.request(method, url, **args)
                    assert response.status_code == 500, (slug, path)
                    failed_db.execute.assert_called_once()
                    contract.check(path, method, response)


def test_required_query_has_no_fabricated_example():
    """既定値のない必須クエリでは入力例を捏造せず、未指定時の422を公開仕様に残す。"""
    from sample_api.core.application import AssetAPI

    asset = AssetAPI()

    @asset.get("/lookup")
    def lookup(term: str):
        return term

    operation = asset.openapi()["paths"]["/lookup"]["get"]
    (param,) = operation["parameters"]
    assert param["required"] and "example" not in param
    assert "422" in operation["responses"]
    assert TestClient(asset).get("/lookup").status_code == 422
