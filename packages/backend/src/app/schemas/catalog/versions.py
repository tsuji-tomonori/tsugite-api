"""公開版の移行先と提供終了日時を定義する。"""

from pydantic import AwareDatetime, Field

from app.schemas.base import Input


#: 公開版の提供終了日時と移行先
class Retirement(Input):
    #: 移行先となる公開版の識別子またはAPI識別名
    successor: str = Field(min_length=1, max_length=100)
    #: この時刻から旧版の転送を停止する日時
    ends_at: AwareDatetime


#: 公開版の提供終了予約
class RetirementChange(Retirement):
    #: 設定画面で読み取った変更前の版番号
    revision: int = Field(ge=1)
