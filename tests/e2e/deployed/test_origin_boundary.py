"""配備後の同一スタックで、利用者の認証情報を使わずにCloudFrontとAPI Gatewayの両経路の応答を照合する。"""

import json
import os
from pathlib import Path

import httpx


def test_deployed_origin_boundary():
    """ヘルスチェックはCloudFront経由で200になり、API Gateway直アクセスは入口で403になる。"""
    outputs = json.loads(Path(os.environ["STACK_OUTPUTS"]).read_text())["TsugiteApi"]
    with httpx.Client(timeout=45, follow_redirects=False) as client:
        public = client.get(outputs["PortalUrl"].rstrip("/") + "/api/health")
        assert public.status_code == 200 and public.json() == {"status": "ok"}
        assert public.headers.get("x-amz-cf-id")
        direct = client.get(outputs["GatewayEndpoint"].rstrip("/") + "/api/health")
        assert direct.status_code == 403 and direct.json() == {"detail": "入口を確認してください"}


def test_sample_gateway_requires_signature():
    """標準配備のサンプルは別のAPI IDを持ち、署名のない在庫照会を拒否する。"""
    outputs = json.loads(Path(os.environ["STACK_OUTPUTS"]).read_text())["TsugiteApi"]
    sample = httpx.URL(outputs["PublicSampleUrl"])
    assert sample.host != httpx.URL(outputs["GatewayEndpoint"]).host
    with httpx.Client(timeout=15, follow_redirects=False) as client:
        response = client.get(sample.join("/sandbox/warehouse-stock/items/TS-01"))
    assert response.status_code == 403
