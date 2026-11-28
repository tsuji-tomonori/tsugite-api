"""配備後の同一スタックで、利用者の認証情報を使わずにCloudFrontとAPI Gatewayの両経路の応答を照合する。"""

import json
import os
import socket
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


def test_private_sample_has_no_public_ingress():
    """外部のランナーから同じプライベート商品の業務パスを直接呼び出せない。"""
    outputs = json.loads(Path(os.environ["STACK_OUTPUTS"]).read_text())["TsugiteApi"]
    assert outputs["PublicSampleUrl"] != outputs["GatewayEndpoint"]
    address = outputs["PrivateSampleUrl"].rstrip("/") + "/warehouse-stock/items"
    with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as client:
        try:
            reply = client.get(address)
        except httpx.ConnectError as exc:
            cause = exc
            while cause is not None and not isinstance(cause, socket.gaierror):
                cause = cause.__cause__ or cause.__context__
            assert isinstance(cause, socket.gaierror) and cause.errno == socket.EAI_NONAME
        else:
            assert reply.status_code == 403, reply.status_code
