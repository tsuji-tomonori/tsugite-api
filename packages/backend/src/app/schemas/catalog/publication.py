"""公開審査の方針・判断と試行条件を定義する。"""

from pydantic import Field

from app.schemas.base import Input
from app.schemas.catalog.fields import Env
from app.schemas.review_flow import ReviewFlow, ReviewStep


#: 管理者が設定する商品公開の条件
class PublicationPolicy(Input):
    #: 条件と先行段階を持つ承認フロー
    flow: ReviewFlow | None = None
    #: 提供ガイドラインの版（未設定は0）
    revision: int = Field(default=0, ge=0)
    #: 申請者と審査者が参照する提供指針
    guidelines: str = Field(default="", max_length=8000)
    #: 承認を必要とする順序
    steps: list[ReviewStep] = Field(default_factory=lambda: ["admin"], min_length=1, max_length=12)


#: 公開申請への判断
class PublicationDecision(Input):
    #: 判断するフロー内の段階番号（0始まり）
    node: int | None = Field(default=None, ge=0, lt=32)
    #: 承認する場合は真
    approved: bool
    #: 判断対象の商品版
    revision: int = Field(ge=1)
    #: 判断の理由
    reason: str = Field(min_length=1, max_length=1000)


#: 未保存のフローに適用する試行条件
class FlowTrial(Input):
    #: 試行する承認経路
    flow: ReviewFlow
    #: 公開申請の設定を試すか
    publication: bool
    #: 提供プロジェクト
    owner: str = Field(min_length=1, max_length=63)
    #: 想定する申請者
    applicant: str = Field(min_length=1, max_length=180)
    #: 申請元プロジェクト
    project: str = Field(min_length=1, max_length=63)
    #: 想定する所属部署
    department: str = Field(default="", max_length=63)
    #: 想定する対象環境
    environment: Env
