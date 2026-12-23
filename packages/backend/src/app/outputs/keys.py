"""APIキーの発行・失効結果を定義する。"""

from typing import Literal, NotRequired, TypedDict

from app.schemas.catalog.fields import Env


#: 発行済み認証情報の登録内容
class KeyMetadata(TypedDict):
    #: 認証方式
    mode: Literal[
        #: 従来方式
        "legacy",
        #: 短期トークン方式
        "bearer",
        #: 利用者を伴うアプリ認証
        "app",
        #: システム間認証
        "system",
    ]
    #: 希望するトークン有効期間（分）
    ttl_minutes: NotRequired[int]
    #: 発行から更新可能になるまでの時間（分）
    refresh_minutes: NotRequired[int]
    #: 対象のAPI操作
    operations: NotRequired[dict[str, list[str]]]
    #: 利用を許可する利用者
    users: NotRequired[list[str]]
    #: この認証情報が選択した商品ごとに使用できる環境
    environments: NotRequired[dict[str, Env]]
    #: ポータルからトークンを取得できるか
    can_portal_exchange: NotRequired[bool]
    #: 認証情報の識別子
    id: str
    #: 認証情報の表示名
    name: str
    #: 利用プロジェクトの識別子
    project: str
    #: APIキーの利用範囲（個人・共有）
    kind: Literal[
        #: 個人用
        "personal",
        #: 共有
        "shared",
    ]
    #: 認証情報の発行者
    creator: str
    #: 対象APIの識別子一覧
    api_ids: list[str]
    #: 認証情報が失効済みか
    revoked: bool


#: 発行した従来方式のAPIキー
class IssuedKey(KeyMetadata):
    #: 発行時のみ表示するAPIキーの秘密値
    secret: str


#: 認証情報の失効結果
class Revoked(TypedDict):
    #: 認証情報が失効済みか
    revoked: bool
