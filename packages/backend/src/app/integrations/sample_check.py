"""配備時に公開・プライベート両方のサンプルから在庫を取得して転送経路を検証する。"""

import json
import os

from app.core.config import Target
from app.integrations.upstream import dispatch


def handler(event, context):
    for kind, name in (("https", "PUBLIC_SAMPLE_URL"), ("private_https", "PRIVATE_SAMPLE_URL")):
        target = Target(
            owner="supply",
            environment="sandbox",
            kind=kind,
            address=os.environ[name],
            sign_gateway=kind == "https",
        )
        reply = dispatch(target, "GET", "/warehouse-stock/items/TS-01", "", b"", {})
        if reply.status_code != 200 or json.loads(bytes(reply.body)) != {"sku": "TS-01", "stock": 12}:
            raise RuntimeError(f"サンプルAPIの応答を確認してください ({kind}, HTTP {reply.status_code})")
