"""認証情報の発行条件と操作権限の応答型を定義する。"""

from typing import NotRequired, TypedDict

from app.outputs.members import NamedMember
from app.schemas.catalog.fields import Env


#: 利用者別の操作を設定する共有利用先
class OperationScope(TypedDict):
    """同じ商品の承認済み共有利用先。"""

    #: 利用権を承認されたプロジェクト
    project: str
    #: 利用権を承認された提供環境
    environment: Env


#: APIの利用者別操作権限
class OperationPolicy(TypedDict):
    #: 対象のAPI操作
    operations: list[str]
    #: 対象の利用者一覧
    members: list[NamedMember]
    #: 利用者ごとに許可されたAPI操作
    permissions: dict[str, list[str]]
    #: 提供者だけが選べる共有利用先
    shared_scopes: NotRequired[list[OperationScope]]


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
    #: 本人用の認証情報に選べる承認済み環境
    approved_environments: list[Env]
    #: 共有の認証情報に選べる承認済み環境
    shared_environments: list[Env]
    #: 本人が承認済みの環境で選べる実効有効期間上限（分）
    environment_max_minutes: dict[Env, int]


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
