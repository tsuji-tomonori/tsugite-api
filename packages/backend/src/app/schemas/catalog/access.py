"""利用申請・審査・権限管理の型を定義する。"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer

from app.schemas.base import Input
from app.schemas.catalog.fields import Answer, Env, FieldLabel
from app.schemas.catalog.tasks import TaskStage
from app.schemas.product_contract import ApplicationEvidence, PublishedShape


#: API利用申請の入力
class Apply(Input):
    #: 利用規約に同意したか
    terms_accepted: bool = False
    #: 申請者が確認した利用条件の版
    offer_version: str = ""
    #: 追加の申請項目に対する回答
    answers: dict[FieldLabel, Answer] = Field(default_factory=dict, max_length=20)
    #: 個人として申請するか
    personal: bool = False
    #: 利用を申請するプロジェクトの識別子
    project: str = Field(pattern=r"^[a-z][a-z0-9-]{0,62}$")
    #: 提供環境
    environment: Env
    #: 利用申請の理由
    reason: str = Field(min_length=1, max_length=1000)


#: 利用申請への処理指示
class Decision(Input):
    #: 判断するフロー内の段階番号（0始まり）
    node: int | None = Field(default=None, ge=0, lt=32)
    #: 申請への処理（承認・却下・取り下げ・取消）
    action: Literal[
        #: 承認
        "approve",
        #: 却下
        "reject",
        #: 取消
        "revoke",
        #: 取り下げ
        "withdraw",
    ]
    #: 更新時の競合検出に使う版番号
    revision: int = Field(ge=1)
    #: 審査・取り下げ・取消の理由
    reason: str = Field(min_length=1, max_length=1000)


#: API利用申請と審査状態
class Right(BaseModel):
    #: 現在の審査段階ごとの宛先と担当者
    tasks: list[TaskStage] = Field(default_factory=list[TaskStage])
    model_config = ConfigDict(from_attributes=True)
    #: 現在の利用者が判断できる段階番号
    reviewable: list[int] = Field(default_factory=list[int])
    #: 利用申請・利用権の識別子
    id: str
    #: カタログ掲載APIの識別子
    asset_id: str
    #: 利用プロジェクトの識別子
    project: str
    #: 提供環境
    environment: Env
    #: 利用申請の理由
    reason: str
    #: 対象利用者の識別子
    subject: str | None = None
    #: 申請者の識別子
    applicant: str | None = None
    #: カタログ掲載APIの名称
    asset_name: str = ""
    #: 審査・取消の理由
    decision_reason: str | None = None
    #: 申請時に保存した利用条件・回答・審査履歴
    application: Annotated[dict[str, Any], PublishedShape(ApplicationEvidence)] = Field(
        default_factory=dict
    )
    #: 現在の承認担当
    stage: str | None = None
    #: 利用申請の審査状態
    status: Literal[
        #: 審査待ち
        "pending",
        #: 承認済み
        "approved",
        #: 却下済み
        "rejected",
        #: 取消済み
        "revoked",
        #: 取り下げ済み
        "withdrawn",
    ]
    #: 更新時の競合検出に使う版番号
    revision: int

    @field_serializer("application")
    def public_application(self, evidence: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in evidence.items() if key != "assignments"}


#: 管理画面で取り消せる承認済みの利用権
class ManagedGrant(BaseModel):
    #: 利用権の識別子
    id: str
    #: 更新時の競合検出に使う版番号
    revision: int
    #: APIの商品名
    asset_name: str
    #: 利用プロジェクトの識別子
    project: str
    #: 利用プロジェクトの名称
    project_name: str
    #: 提供環境
    environment: Env
    #: 個人利用権を持つ利用者の識別子
    subject: str | None
    #: 個人利用権を持つ利用者の表示名
    holder_name: str | None
