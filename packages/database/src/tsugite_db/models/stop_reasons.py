"""通常の監査明細とは分けて、人が確定した停止理由を保存する。"""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


#: 限定閲覧の停止理由
class StopReason(Base):
    """既存の確定停止イベントに対応する対象別の理由。

    API版または組織を実際に停止したイベントにつき一行。
    """

    __tablename__ = "stop_reasons"

    #: API版または組織の区別
    kind: Mapped[str] = mapped_column(String(8), primary_key=True)
    #: 停止したAPI版または部署・プロジェクトの識別子
    target: Mapped[str] = mapped_column(String(64), primary_key=True)
    #: 対象の停止を確定した監査イベントと同じリクエスト識別子
    request_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    #: 閲覧資格を確認した場合にのみ返す、入力された停止理由
    reason: Mapped[str | None] = mapped_column(String(500))
