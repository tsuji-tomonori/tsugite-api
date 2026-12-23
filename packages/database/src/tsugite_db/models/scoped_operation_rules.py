"""版・提供環境・共有利用プロジェクト・本人に限定した追加の許可操作。"""

from sqlalchemy import Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


#: 共有利用先に限定した本人の操作制限
class ScopedOperationRule(Base):
    """商品全体の本人別ルールに追加する操作制限。

    商品版・提供環境・共有利用プロジェクト・本人の組み合わせごとに1行を保持します。
    """

    __tablename__ = "scoped_operation_rules"
    __table_args__ = (
        Index("ix_scoped_operation_rules_asset_subject", "asset_id", "subject"),
        Index("ix_scoped_operation_rules_project", "project"),
    )
    #: 対象の商品版
    asset_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    #: 対象の提供環境
    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    #: 共有利用プロジェクト
    project: Mapped[str] = mapped_column(String(64), primary_key=True)
    #: 対象の利用者
    subject: Mapped[str] = mapped_column(String(180), primary_key=True)
    #: 許可する操作のJSON配列
    ops: Mapped[str] = mapped_column(Text)
    #: 更新の競合検出に使う版番号
    revision: Mapped[int] = mapped_column(default=1)
    __mapper_args__ = {"version_id_col": revision}
