"""本人が明示して提供元に送った問い合わせを運営あてとは別に保存する。"""

from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, now


#: 明示共有した提供元への問い合わせ
class ProviderInquiry(Base):
    """提供元へ明示共有した受付とその回答

    本人が特定商品の提供元への共有を確定した受付を1件ずつ保存し、本文は依頼者と有効な割当担当者以外へ公開しません。
    """

    __tablename__ = "provider_inquiries"
    __table_args__ = (
        Index("ix_provider_inquiries_requester_at_id", "requester", "at", "id"),
        Index("ix_provider_inquiries_assignee_at_id", "assignee", "at", "id"),
        Index("ix_provider_inquiries_asset_owner", "asset_id", "owner"),
        Index("ix_provider_inquiries_at_id", "at", "id"),
    )
    #: 受付識別子
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    #: 明示共有した本人の識別子
    requester: Mapped[str] = mapped_column(String(180))
    #: 当該商品の識別子
    asset_id: Mapped[str] = mapped_column(String(32))
    #: 受付時点の提供先
    owner: Mapped[str] = mapped_column(String(64))
    #: 受付時点の商品名
    asset_name: Mapped[str] = mapped_column(String(120))
    #: 明示共有した件名
    title: Mapped[str] = mapped_column(String(120))
    #: 明示共有した本文
    question: Mapped[str] = mapped_column(Text)
    #: 現在の明示割当の担当者識別子
    assignee: Mapped[str | None] = mapped_column(String(180))
    #: 担当者の確定回答
    answer: Mapped[str | None] = mapped_column(Text)
    #: 受付日時
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    #: 回答日時
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    #: 本人の回答確認状態
    confirmed: Mapped[bool] = mapped_column(default=False)
    #: 同時確定の照合に使う受付版
    revision: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": revision}
