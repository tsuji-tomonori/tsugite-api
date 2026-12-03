"""カタログの監査履歴の応答型を定義する。"""

from pydantic import BaseModel, ConfigDict

from app.schemas.base import DatabaseTime


#: 監査履歴の明細
class Audit(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    #: 監査対象の操作日時
    at: DatabaseTime
    #: 操作した利用者・システムの識別子
    actor: str
    #: 操作の対象となった利用者の識別子
    target_subject: str | None = None
    #: 利用プロジェクトの識別子
    project: str
    #: 提供プロジェクトの識別子
    owner: str
    #: カタログ掲載APIの識別子
    asset_id: str
    #: 提供環境
    environment: str
    #: 操作種別
    action: str
    #: 監査記録の詳細
    detail: str
    #: リクエスト識別子
    request_id: str
