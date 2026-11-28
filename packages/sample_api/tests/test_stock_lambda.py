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


@pytest.mark.usefixtures("lambda_event_loop")
def test_sample_serves_public_http_and_private_rest_events(monkeypatch):
    """公開ゲートウェイの環境パスとプライベートREST APIのステージから同じ在庫を取得する。"""
    path = "/warehouse-stock/items/TS-01"
    public_path = "/sandbox" + path
    monkeypatch.setitem(handler.config, "api_gateway_base_path", "/sandbox")
    public = handler(
        {
            "version": "2.0",
            "rawPath": public_path,
            "headers": {},
            "requestContext": {"http": {"method": "GET", "path": public_path, "sourceIp": "127.0.0.1"}},
        },
        None,
    )
    monkeypatch.setitem(handler.config, "api_gateway_base_path", "/")
    private = handler(
        {
            "resource": "/{proxy+}",
            "httpMethod": "GET",
            "path": path,
            "headers": {},
            "requestContext": {"stage": "sample", "identity": {"sourceIp": "10.0.0.1"}},
        },
        None,
    )
    for response in (public, private):
        assert response["statusCode"] == 200
        assert json.loads(response["body"]) == {"sku": "TS-01", "stock": 12}
