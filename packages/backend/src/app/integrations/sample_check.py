"""配備時に公開・プライベート両方のサンプルから在庫を取得して転送経路を検証する。"""

import json
import os

from app.core.config import Target
from app.integrations.upstream import dispatch


def handler(event, context):
    for private, name in ((False, "PUBLIC_SAMPLE_URL"), (True, "PRIVATE_SAMPLE_URL")):
        target = Target(
            owner="supply",
            environment="sandbox",
            kind="private_https" if private else "https",
            address=os.environ[name],
            sign_gateway=True,
        )
        reply = dispatch(target, "GET", "/warehouse-stock/items/TS-01", "", b"", {})
        if reply.status_code != 200 or json.loads(bytes(reply.body)) != {"sku": "TS-01", "stock": 12}:
            raise RuntimeError(
                f"サンプルAPIの応答を確認してください ({target.kind}, HTTP {reply.status_code})"
            )
