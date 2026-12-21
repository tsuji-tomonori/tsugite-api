"""管理者が確認できる直接所属の件数とリーダー表示名を定義する。"""

from typing import TypedDict


#: 確認対象の組織ごとの直接所属とリーダー
class UnitSummary(TypedDict):
    #: 部署・プロジェクトの識別子
    unit_id: str
    #: 有効な直接所属の人数。不明な場合はnull
    member_count: int | None
    #: リーダーの表示名。不明な場合はnull
    leaders: list[str] | None


#: 一覧ページで選んだ組織の所属集計
class UnitSummaries(TypedDict):
    #: 表示中の組織の所属集計
    units: list[UnitSummary]
