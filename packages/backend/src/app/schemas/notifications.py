"""notifications のAPIで扱う入出力モデルを定義する。"""

from pydantic import BaseModel, Field

from app.schemas.base import DatabaseTime, Input


#: 送信する通知
class Message(Input):
    #: 通知の件名
    title: str = Field(min_length=1, max_length=160)
    #: 通知本文
    body: str = Field(min_length=1, max_length=3000)
    #: 通知先プロジェクトの識別子
    project: str = Field(min_length=1, max_length=64)
    #: カタログ掲載APIの識別子
    asset_id: str = ""


#: 自分が判断を終えた承認依頼
class TaskReview(BaseModel):
    #: 判断した段階を一意に示す識別子
    id: str
    #: この判断が申請全体を終了したか
    final: bool = True
    #: 判断時刻
    at: DatabaseTime
    #: 対象商品の名称
    name: str
    #: 審査の種類と結果
    action: str
    #: 判断理由
    detail: str
    #: 対象プロジェクト
    project: str
    #: 対象環境
    environment: str
    #: 途中判断時点で記録した申請者
    review_applicant: str | None = None
    #: 途中判断時点で記録した利用目的
    review_purpose: str | None = None
    #: 途中判断時点で記録した個人またはプロジェクトの範囲
    review_scope: str | None = None
    #: この判断直後の次の承認担当
    review_next_stage: str | None = None
