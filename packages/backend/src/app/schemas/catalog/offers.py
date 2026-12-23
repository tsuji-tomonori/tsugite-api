"""環境別の利用条件と申請時の質問を定義する。"""

from typing import Literal, Self

from pydantic import Field, model_validator

from app.schemas.base import Input
from app.schemas.catalog.fields import Answer, FieldLabel
from app.schemas.review_flow import ReviewFlow, ReviewStep

Route = Literal[
    #: 従来方式
    "legacy",
    #: 自動承認
    "auto",
    #: 提供者
    "provider",
    #: 部署
    "department",
    #: 部署承認後に提供者が承認
    "department_provider",
    #: 個別指定の承認経路
    "custom",
    #: 図で定義した承認経路
    "flow",
]


#: 利用申請の追加質問
class ApplicationField(Input):
    #: 申請画面の質問名
    label: FieldLabel
    #: 回答が必須か
    required: bool = True
    #: 申請で受理する回答の候補
    allowed_values: list[Answer] = Field(default_factory=list, max_length=100)


#: 環境別の利用条件・承認設定
class Offer(Input):
    #: 条件と先行段階を持つ承認フロー
    flow: ReviewFlow | None = None
    #: 申請者に表示する案内
    instructions: str = Field("", max_length=4000)
    #: 利用規約の本文
    terms: str = Field("", max_length=8000)
    #: 申請の承認経路
    route: Route = "provider"
    #: この環境で自動承認する申請者の部署（未設定は既存経路に従う）
    auto_department: str | None = Field(None, min_length=1, max_length=63)
    #: この環境の呼び出しに適用するトークン有効期間の上限（分）
    token_lifetime_minutes: int | None = Field(None, ge=1, le=60)
    #: 承認担当の順序
    steps: list[ReviewStep] = Field(default_factory=list[str], max_length=12)
    #: 追加の申請項目
    fields: list[ApplicationField] = Field(default_factory=list[ApplicationField], max_length=20)

    @model_validator(mode="after")
    def unique_labels(self) -> Self:
        if (self.route == "flow") != (self.flow is not None):
            raise ValueError("フローを使用する場合は承認経路を指定してください")
        if (self.route == "custom") != bool(self.steps):
            raise ValueError("カスタム承認には承認者を1段階以上設定してください")
        if len({f.label for f in self.fields}) != len(self.fields):
            raise ValueError("申請項目の名前が重複しています")
        return self
