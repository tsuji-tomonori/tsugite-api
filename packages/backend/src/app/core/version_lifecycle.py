"""商品と環境に設定された版の提供期間を判定する。"""

import json
from datetime import datetime

from tsugite_db.models import now


def expired(asset, environment):
    windows = json.loads(asset.retirements) if getattr(asset, "retirements", None) else {}
    window = windows.get(environment)
    return bool(window and now() >= datetime.fromisoformat(window["ends_at"]))


def expired_at_snapshot(asset, environment, *, at: datetime):
    """読み取り専用の集計時点で旧版の期限を判定する。"""
    snapshot_windows = json.loads(asset.retirements) if getattr(asset, "retirements", None) else {}
    snapshot_window = snapshot_windows.get(environment)
    return bool(snapshot_window and at >= datetime.fromisoformat(snapshot_window["ends_at"]))
