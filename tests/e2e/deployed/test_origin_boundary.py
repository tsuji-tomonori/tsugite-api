"""配備後の同一スタックで、利用者の認証情報を使わずにCloudFrontとAPI Gatewayの両経路の応答を照合する。"""

import json
import os
from pathlib import Path

import httpx

from packages.frontend.src.web_app.content.guide_content import GUIDES
from packages.frontend.src.web_app.content.guide_page_paths import page_filename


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


def test_deployed_guide_pages():
    """全手順の三つの表示版をCloudFront経由で開き、検証済みのHTMLと一致する。"""
    outputs = json.loads(Path(os.environ["STACK_OUTPUTS"]).read_text())["TsugiteApi"]
    source = Path("artifacts/guide-pages")
    with httpx.Client(base_url=outputs["PortalUrl"], timeout=30) as client:
        for guide in GUIDES:
            for number in range(1, len(guide.walkthrough) + 1):
                for mode in ("auto", "light", "dark"):
                    name = page_filename(f"{guide.id}-{number}", mode)
                    response = client.get(f"/guide-pages/{name}")
                    assert response.status_code == 200, name
                    assert response.headers["content-type"].split(";")[0] == "text/html", name
                    assert response.content == (source / name).read_bytes(), name
