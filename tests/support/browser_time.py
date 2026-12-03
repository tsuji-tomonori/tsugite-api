"""端末時刻で表示した一覧のセルを、元の日時から独立に照合する。"""

from datetime import datetime
from zoneinfo import ZoneInfo

from playwright.sync_api import Locator, expect


def expect_tokyo_time(cell: Locator) -> str:
    raw = cell.get_attribute("title")
    assert raw
    stamp = datetime.fromisoformat(raw)
    assert stamp.utcoffset() is not None
    local = stamp.astimezone(ZoneInfo("Asia/Tokyo")).strftime("%Y/%m/%d %H:%M:%S")
    expect(cell).to_contain_text(local)
    return local
