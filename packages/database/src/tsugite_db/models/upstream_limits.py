"""商品・環境単位の送信レートと次の予約時刻を定義する。"""

from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


#: 上流への送信枠
class UpstreamLimit(Base):
    """商品・環境全体で共有する送信枠

    理論到着時刻を同じ行で原子的に更新し、複数プロジェクトの予約を合算します。
    """

    __tablename__ = "upstream_limits"
    #: 商品識別子
    asset_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    #: 提供環境
    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    #: 秒間の持続レート
    rate: Mapped[int]
    #: 同時に許す予約数
    burst: Mapped[int]
    #: 予約済みの理論到着時刻（UTCマイクロ秒）
    scheduled_us: Mapped[int] = mapped_column(BigInteger)
