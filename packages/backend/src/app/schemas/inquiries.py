"""inquiries のAPIで扱う入出力モデルを定義する。"""

from unicodedata import category
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.base import DatabaseTime, Input


#: 運営への問い合わせ内容
class InquirySubmission(Input):
    #: 問い合わせの識別子
    inquiry_id: UUID
    #: 問い合わせ本文
    question: str = Field(min_length=2, max_length=2000)
    #: 本文とは別の件名（未入力や旧クライアントでは未設定）
    title: str | None = Field(default=None, max_length=120)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str | None) -> str | None:
        if value is not None and any(category(char) in {"Cc", "Zl", "Zp"} for char in value):
            raise ValueError("件名には改行や制御文字を入力できません")
        return value.strip() or None if value is not None else None


#: 問い合わせへの回答
class InquiryReply(Input):
    #: 回答本文
    answer: str = Field(min_length=2, max_length=2000)


#: 問い合わせの受付・回答履歴
class InquiryRecord(BaseModel):
    #: 問い合わせの識別子
    inquiry_id: str
    #: 問い合わせ本文
    question: str
    #: 問い合わせ件名。未設定の場合に本文から推定しない
    title: str | None = None
    #: 運営あて一覧の管理者に限り表示する、現在の送信者名
    sender_name: str | None = None
    #: 回答本文
    answer: str | None
    #: 問い合わせ受付日時
    at: DatabaseTime
    #: 回答後に利用者の確認を待っているか
    awaiting_confirmation: bool = False
    #: 閲覧者本人の問い合わせか
    own: bool = False
    #: 回答日時
    answered_at: DatabaseTime | None


#: 同じ時点で取得した問い合わせの二列
class InquiryBoard(BaseModel):
    #: 未回答の問い合わせ
    unanswered: list[InquiryRecord]
    #: 回答済みの問い合わせ
    answered: list[InquiryRecord]


#: 同じ時点で取得した状態別の問い合わせ
class InquiryBoardLanes(BaseModel):
    #: 未回答の問い合わせ
    unanswered: list[InquiryRecord]
    #: 確認待ちの問い合わせ
    awaiting: list[InquiryRecord]
    #: 確認を終えた問い合わせ
    completed: list[InquiryRecord]
    #: 閲覧範囲内の確認待ち総件数
    awaiting_count: int
    #: 閲覧範囲内の未回答総件数
    open_count: int = 0
    #: 閲覧範囲内の完了総件数
    completed_count: int = 0
