"""invocation_logs テーブルの列と型を定義する。"""

from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, now


#: API呼び出し履歴
class AccessLog(Base):
    """API呼び出し記録

    転送APIが記録した1リクエストの呼び出し元、対象、応答結果を保存します。
    """

    __tablename__ = "invocation_logs"
    __table_args__ = (
        Index("ix_invocation_logs_at", "at"),
        Index("ix_invocation_logs_period_rejection_ref", "period_rejection_ref"),
        Index("ix_invocation_logs_actor_at_request_id", "actor", "at", "request_id"),
    )
    #: 呼び出しのリクエスト識別子
    request_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    #: APIの呼び出し日時
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    #: 呼び出し元の利用者・システム識別子
    actor: Mapped[str] = mapped_column(String(180))
    #: 提供プロジェクトの識別子
    owner: Mapped[str] = mapped_column(String(64))
    #: 呼び出し元プロジェクトの識別子
    project: Mapped[str] = mapped_column(String(64))
    #: 呼び出したAPIの識別子
    asset_id: Mapped[str] = mapped_column(String(32))
    #: 呼び出した環境
    environment: Mapped[str] = mapped_column(String(16))
    #: 利用した認証情報の識別子
    key_id: Mapped[str | None] = mapped_column(String(32))
    #: HTTPメソッド
    method: Mapped[str] = mapped_column(String(16))
    #: 呼び出したAPI操作
    operation: Mapped[str] = mapped_column(Text)
    #: HTTPステータスコード
    status: Mapped[int]
    #: 応答時間（ミリ秒）
    duration_ms: Mapped[int]
    #: 呼び出し時のログ重要度・発生画面・運用作業
    diagnostics: Mapped[str | None] = mapped_column(Text)
    #: プロジェクト別上限の拒否にだけ記録する内部の世代・期間参照
    period_rejection_ref: Mapped[str | None] = mapped_column(String(64))
    #: 転送を確定した時に照合できたOpenAPIの公開版
    spec_release_number: Mapped[int | None]
    #: 呼び出し時に照合した公開OpenAPI仕様のinfo.version
    spec_api_version: Mapped[str | None] = mapped_column(Text)
    #: 転送を許可した利用権の承認根拠（手動または自動）
    approval_basis: Mapped[str | None] = mapped_column(String(16))
    #: 転送を許可した利用権を承認した業務監査のリクエスト識別子
    approval_request_id: Mapped[str | None] = mapped_column(String(64))
