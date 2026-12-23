"""呼び出し履歴と監視・集計の応答型を定義する。"""

from datetime import datetime
from typing import NotRequired, TypedDict

from app.outputs.notifications import Unread


#: API呼び出し履歴
class AccessLog(TypedDict):
    #: APIの呼び出し日時
    at: datetime
    #: リクエスト識別子
    request_id: str
    #: 呼び出し元の利用者・システム識別子
    actor: str
    #: 認証情報の識別子
    key_id: str | None
    #: 提供プロジェクトの識別子
    owner: str
    #: 利用プロジェクトの識別子
    project: str
    #: カタログ掲載APIの識別子
    asset_id: str
    #: 提供環境
    environment: str
    #: HTTPメソッド
    method: str
    #: 呼び出したAPI操作
    operation: str
    #: HTTPステータスコード
    status: int
    #: 応答時間（ミリ秒）
    duration_ms: int


#: 1回のAPI呼び出しの詳細
class AccessLogDetail(AccessLog):
    #: 呼び出し処理の開始日時
    started_at: datetime | None
    #: 応答結果が確定した日時
    responded_at: datetime | None
    #: 記録されたエラー理由のコード
    error_code: str | None
    #: 監査詳細のみ：実行時に照合した仕様の公開版。記録がなければ項目を返さない。
    spec_release_number: NotRequired[int]
    #: 呼び出し時に照合した公開OpenAPI仕様のinfo.version
    spec_api_version: NotRequired[str]
    #: 監査詳細のみ：利用権の承認根拠（manual / automatic）。記録がなければ項目を返さない。
    approval_basis: NotRequired[str]
    #: 監査詳細のみ：既存の権限で参照できる最終承認のリクエスト識別子。
    approval_request_id: NotRequired[str]


#: 集計区間ごとの呼び出し実績
class MetricPoint(TypedDict):
    #: 集計区間の開始日時
    at: datetime
    #: 呼び出し件数
    calls: int
    #: 成功応答件数
    success: int
    #: エラー応答件数
    errors: int
    #: アクセス拒否件数
    denied: int
    #: 最長応答時間（ミリ秒）
    max_ms: int
    #: 平均応答時間（ミリ秒）
    avg_ms: float


#: 期間別のAPI利用統計
class Metrics(TypedDict):
    #: 集計開始日時
    start: datetime
    #: 集計終了日時
    end: datetime
    #: 集計間隔（分）
    minutes: int
    #: 集計区間ごとの実績
    points: list[MetricPoint]


#: ダッシュボードの集計結果
class Dashboard(Unread):
    #: 公開中のAPI件数
    published: int
    #: 管理対象の掲載API件数
    inventory: int
    #: 審査待ちの利用申請件数
    pending: int
    #: 承認済みの利用申請件数
    approved: int
    #: 呼び出し件数
    calls: int
    #: エラー応答件数
    errors: int


#: 選択した所属プロジェクトで本人の利用条件を満たすAPI版・環境の組数
class ActiveAccessRightCount(TypedDict):
    #: 本人付与と所属先の共有付与を重複させない有効件数
    active_count: int
    #: 同じ商品の版と提供環境を重複させない有効な商品数
    active_product_count: int
    #: 判定に用いたサーバーのUTC日時
    as_of: datetime


#: 利用統計の集計対象
class Dimension(TypedDict):
    #: カタログ掲載APIの識別子
    asset_id: str
    #: API名
    name: str
    #: 利用プロジェクトの識別子
    project: str


#: 監視対象のAPI・プロジェクト・環境
class ManagementTarget(Dimension):
    #: 監視対象の識別子
    id: str
    #: 利用プロジェクトの表示名
    project_label: NotRequired[str]
    #: 提供環境
    environment: str


#: 環境別の月間応答時間
class MonthlyLatency(TypedDict):
    #: UTCの集計年月
    month: str
    #: 提供環境
    environment: str
    #: 対象の呼び出し件数
    calls: int
    #: 最近順位法の95パーセンタイル応答時間（ミリ秒）
    p95_ms: int | None
