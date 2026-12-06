"""商品と環境に設定された版の提供期間を判定する。"""

import json
from datetime import datetime

from tsugite_db.models import now


def expired(asset, environment):
    windows = json.loads(asset.retirements) if getattr(asset, "retirements", None) else {}
    window = windows.get(environment)
    return bool(window and now() >= datetime.fromisoformat(window["ends_at"]))
