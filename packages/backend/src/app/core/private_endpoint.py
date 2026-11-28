"""同一リージョンのプライベートAPI Gatewayのホスト名を検証する。"""

import os
import re


def private_host(host):
    region = re.escape(os.getenv("AWS_REGION", "ap-northeast-1"))
    return bool(re.fullmatch(rf"[a-z0-9]{{10}}\.execute-api\.{region}\.amazonaws\.com", host))
