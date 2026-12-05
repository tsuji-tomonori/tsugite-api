"""在庫サンプルが操作に応じたステータスとJSON応答を返す。"""

import json

import pytest
from sample_api.main import handler


@pytest.mark.parametrize(
    ("path", "status", "body"),
    [
        pytest.param(
            "/items",
            200,
            {"items": [{"sku": "TS-01", "stock": 12}]},
            id="list",
            marks=pytest.mark.case_detail("登録されている商品の在庫一覧を返す"),
        ),
        pytest.param(
            "/items/TS-01",
            200,
            {"sku": "TS-01", "stock": 12},
            id="detail",
            marks=pytest.mark.case_detail("指定した商品の在庫を返す"),
        ),
        pytest.param(
            "/items/UNKNOWN",
            404,
            {"message": "商品が見つかりません"},
            id="missing",
            marks=pytest.mark.case_detail("未登録の商品は該当なしと返す"),
        ),
    ],
)
@pytest.mark.usefixtures("lambda_event_loop")
def test_stock_response(path: str, status: int, body: dict[str, object]) -> None:
    """在庫サンプルが操作に応じたステータスとJSON応答を返す。"""
    result = handler(
        {
            "version": "2.0",
            "rawPath": path,
            "requestContext": {"http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1"}},
            "headers": {},
        },
        None,
    )
    assert result["statusCode"] == status
    assert result["headers"]["content-type"] == "application/json"
    assert json.loads(result["body"]) == body


@pytest.mark.parametrize(
    "environment",
    [
        pytest.param("sandbox", marks=pytest.mark.case_detail("検証環境の接頭辞を外して転送する")),
        pytest.param("staging", marks=pytest.mark.case_detail("準本番環境の接頭辞を外して転送する")),
        pytest.param("production", marks=pytest.mark.case_detail("本番環境の接頭辞を外して転送する")),
    ],
)
@pytest.mark.usefixtures("lambda_event_loop")
def test_sample_gateway_environment_path(monkeypatch, environment):
    """Gatewayから届いた環境付きの商品パスで在庫の詳細を取得する。"""
    from runpy import run_path

    from sample_api import main

    monkeypatch.setenv("SAMPLE_GATEWAY_PREFIX", "/" + environment)
    entrypoint = run_path(main.__file__)["handler"]
    path = f"/{environment}/warehouse-stock/items/TS-01"
    result = entrypoint(
        {
            "version": "2.0",
            "rawPath": path,
            "headers": {},
            "requestContext": {"http": {"method": "GET", "path": path, "sourceIp": "127.0.0.1"}},
        },
        None,
    )
    assert result["statusCode"] == 200
    assert json.loads(result["body"]) == {"sku": "TS-01", "stock": 12}


@pytest.mark.usefixtures("lambda_event_loop")
def test_sample_publication_probe(monkeypatch):
    """環境名だけの接続確認には転送先を示さず、本文なしの成功を返す。"""
    from runpy import run_path

    from sample_api import main

    monkeypatch.setenv("SAMPLE_GATEWAY_PREFIX", "/sandbox")
    entrypoint = run_path(main.__file__)["handler"]
    path = "/sandbox"
    result = entrypoint(
        {
            "version": "2.0",
            "rawPath": path,
            "headers": {},
            "requestContext": {"http": {"method": "HEAD", "path": path, "sourceIp": "127.0.0.1"}},
        },
        None,
    )
    assert result["statusCode"] == 204
    assert "location" not in result["headers"] and not result["body"]
