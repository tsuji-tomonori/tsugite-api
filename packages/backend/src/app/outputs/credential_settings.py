"""認証情報の発行条件と操作権限の応答型を定義する。"""

from typing import TypedDict

from app.outputs.members import NamedMember


#: APIの利用者別操作権限
class OperationPolicy(TypedDict):
    #: 対象のAPI操作
    operations: list[str]
    #: 対象の利用者一覧
    members: list[NamedMember]
    #: 利用者ごとに許可されたAPI操作
    permissions: dict[str, list[str]]


#: 設定した有効期間上限と継承上限
class Limit(TypedDict):
    #: 上位の設定による有効期間上限（分）
    inherited_minutes: int
    #: トークンの有効期間上限（分）
    max_minutes: int | None


#: 認証情報の発行対象API
class CredentialAsset(TypedDict):
    #: カタログ掲載APIの識別子
    id: str
    #: API名
    name: str
    #: 対象のAPI操作
    operations: list[str]
    #: トークンの有効期間上限（分）
    max_minutes: int


#: 組織ごとのトークン有効期間上限
class UnitLimit(TypedDict):
    #: 有効期間上限を設定した組織名
    name: str
    #: 組織の有効期間上限（分）
    minutes: int


#: 認証情報の発行条件と選択肢
class CredentialOptions(TypedDict):
    #: 発行対象に選べるAPI
    assets: list[CredentialAsset]
    #: 対象の利用者一覧
    members: list[NamedMember]
    #: 組織別の有効期間上限
    limits: list[UnitLimit]
    #: トークンの有効期間上限（分）
    max_minutes: int
    #: 対象プロジェクトの管理権限があるか
    may_manage: bool
