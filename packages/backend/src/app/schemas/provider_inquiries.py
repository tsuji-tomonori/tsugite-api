"""提供元宛ての明示共有・割当・回答の入出力。"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.base import Input
from app.schemas.inquiries import InquiryReply, InquirySubmission


#: 提供元への問い合わせ送信
class ProviderInquirySubmission(InquirySubmission):
    """既存の運営あての送信とは異なる、特定の提供元への明示共有。"""

    #: 商品識別子
    asset_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    #: この提供元への明示共有の同意
    share_with_provider: Literal[True]

    @field_validator("share_with_provider", mode="before")
    @classmethod
    def explicit_consent(cls, value: object) -> object:
        if value is not True:
            raise ValueError("この提供元への共有を明示して選んでください")
        return value


#: 提供元問い合わせの担当変更
class ProviderInquiryAssignment(Input):
    """管理者による現行版への担当設定または解除。"""

    #: 同時操作の照合に使う受付版
    revision: int = Field(ge=1)
    #: 当該提供元の担当者識別子。解除の場合は未設定
    assignee: str | None = Field(max_length=180)


#: 提供元問い合わせの回答
class ProviderInquiryReply(InquiryReply):
    """同じ担当割当の版を確認して回答する。"""

    #: 同時操作の照合に使う受付版
    revision: int = Field(ge=1)


#: 提供元問い合わせの一覧レコード
class ProviderInquirySummary(BaseModel):
    """一覧と割当対象の安全な投影。"""

    #: 受付識別子
    inquiry_id: str
    #: 商品識別子
    asset_id: str
    #: 受付時点の商品名
    asset_name: str
    #: 受付の件名。割当一覧では非表示
    title: str | None
    #: 受付の進行状態
    status: Literal["未割当", "回答待ち", "利用者確認待ち", "完了"]
    #: 同時操作の照合に使う受付版
    revision: int


#: 提供元問い合わせの権限内詳細
class ProviderInquiryDetail(ProviderInquirySummary):
    """受付本人または現在の当該提供元の担当者が見る詳細。"""

    #: 明示共有した本文
    question: str
    #: 担当者が確定した回答
    answer: str | None
    #: 閲覧中の利用者が受付本人か
    own: bool


#: 提供元問い合わせの担当候補
class ProviderInquiryCandidate(BaseModel):
    """管理者の担当候補。メール・利用者属性は不要。"""

    #: 担当候補の識別子
    subject: str
    #: 管理者向けの担当候補表示名
    label: str
