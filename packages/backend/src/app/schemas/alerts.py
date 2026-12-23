"""alerts のAPIで扱う入出力モデルを定義する。"""

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.base import Input
from app.schemas.catalog.fields import Env


#: 呼び出し件数の監視条件
class Rule(Input):
    #: カタログ掲載APIの識別子
    asset_id: str
    #: 利用プロジェクトの識別子
    project: str
    #: 提供環境
    environment: Env
    #: 通知・停止の判定に使う呼び出し件数
    threshold: int = Field(ge=1, le=100000000)
    #: 呼び出し件数の集計区間（分）
    minutes: Literal[1, 5, 15, 60, 1440]
    #: 上限到達後の呼び出しを停止するか
    stop: bool
    #: 監視ルールが有効か
    enabled: bool = True


#: 呼び出し件数の監視設定と実績
class RuleObservation(Input):
    #: この期間に対象ルールが通知を記録した
    threshold_notice_recorded: bool
    #: その呼び出しの実応答。まだ応答が記録されていなければnull
    threshold_response_status: int | None
    #: この期間に対象ルール自身が429を返した
    project_period_rejection_observed: bool


#: 呼び出し件数の監視設定と実績
class RuleResult(Rule):
    #: API名
    name: str
    #: 呼び出し件数
    calls: int
    #: 現在のUTC固定集計区間が終了する時刻（この時刻を含まない）
    window_ends_at_utc: datetime
    #: 所有者が閲覧する、現在の世代・期間について記録済みの事実
    observation: RuleObservation | None = None


#: 商品・環境の送信枠
class TrafficLimit(Input):
    #: 秒間の持続レート
    rate: int = Field(ge=1, le=1000)
    #: 同時に受理する最大件数
    burst: int = Field(ge=1, le=10000)
