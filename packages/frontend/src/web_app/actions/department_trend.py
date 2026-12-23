"""担当部署の既存UTC集計を、欠けた時間帯と区別して画面へ渡す。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

HOUR = timedelta(hours=1)
HOURS = 24
Point = tuple[datetime, int, int]
Trend = tuple[datetime, datetime, tuple[Point, ...]]


def period(now: datetime) -> tuple[datetime, datetime]:
    """現在を上限に、進行中を含む直近24個のUTC時間枠を求める。"""
    end = now.astimezone(UTC)
    last = (end - timedelta(microseconds=1)).replace(minute=0, second=0, microsecond=0)
    return last - (HOURS - 1) * HOUR, end


def utc_time(value: object) -> datetime:
    """タイムゾーンが明示された時刻だけをUTCにそろえる。"""
    if not isinstance(value, str):
        raise ValueError("日時がありません")
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError("タイムゾーンがありません")
    return stamp.astimezone(UTC)


def read_trend(data: object, start: datetime, end: datetime) -> Trend | None:
    """受け取った期間・刻み・全時間枠が一致する場合だけ実績を表示する。"""
    if not isinstance(data, dict):
        return None
    rows = data.get("points")
    if data.get("minutes") != 60 or not isinstance(rows, list) or len(rows) != HOURS:
        return None
    points: list[Point] = []
    try:
        if (utc_time(data.get("start")), utc_time(data.get("end"))) != (start, end):
            return None
        for offset, row in enumerate(rows):
            if not isinstance(row, dict):
                return None
            at = utc_time(row.get("at"))
            calls, errors = row.get("calls"), row.get("errors")
            if (
                at != start + offset * HOUR
                or type(calls) is not int
                or type(errors) is not int
                or not 0 <= errors <= calls
            ):
                return None
            points.append((at, calls, errors))
    except ValueError:
        return None
    except OverflowError:
        return None
    return start, end, tuple(points)
