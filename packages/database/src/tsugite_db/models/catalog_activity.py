"""商品閲覧・検索結果・ポータル利用の記録を定義する。"""

from datetime import datetime

from sqlalchemy import DateTime, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, now


#: 商品への関心とポータル利用
class CatalogActivity(Base):
    """ポータル利用記録

    利用者の日別の起動、商品詳細の閲覧、検索結果に含まれた商品を記録します。
    """

    __tablename__ = "catalog_activity"
    __table_args__ = (Index("ix_catalog_activity_at", "at"),)

    #: 閲覧または検索結果の一意な識別子
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    #: 利用日時
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    #: 利用者識別子
    subject: Mapped[str] = mapped_column(String(180))
    #: 利用の種類
    kind: Mapped[str] = mapped_column(String(12))
    #: 対象商品
    asset_id: Mapped[str] = mapped_column(String(32))
    #: 利用時点の所属プロジェクト一覧
    projects: Mapped[str] = mapped_column(Text)
    #: 利用時点の所属組織と上位組織
    units: Mapped[str] = mapped_column(Text)
    #: 商品が検索結果に含まれたときの質問
    question: Mapped[str] = mapped_column(Text)
