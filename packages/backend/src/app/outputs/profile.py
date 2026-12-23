"""ログイン利用者の所属と権限の応答型を定義する。"""

from typing import NotRequired, TypedDict


#: 利用者に表示できる接続先
class VisibleTarget(TypedDict):
    #: 提供プロジェクトの識別子
    owner: str
    #: 提供環境
    environment: str


#: 利用者のメタデータ項目
class MetadataField(TypedDict):
    #: メタデータのキー
    key: str
    #: 項目の表示名
    label: str
    #: 業務機能で使用中のデータパーツか
    builtin: bool
    #: 値の名称を全利用者に公開するか
    public_values: bool
    #: 兼務するメンバーを通じて値を閲覧できるリーダーの所属項目
    leader_field: str
    #: 管理者だけが参照できる個別値の公開範囲
    value_scopes: NotRequired[dict[str, str]]


#: ログイン利用者の所属と権限
class Profile(TypedDict):
    #: 対象範囲を指定する新しい設定を書き込めるか
    scoped_write_available: NotRequired[bool]
    #: 閲覧できる画面ルート
    allowed_screens: list[str]
    #: 商品利用状況の閲覧権限
    can_view_interest: NotRequired[bool]
    #: ナビゲーションに表示するメタデータ項目
    metadata_fields: list[MetadataField]
    #: 本人のメタデータ（項目キーごとの値の識別子）
    metadata: dict[str, list[str]]
    #: 管理者が参照できるプロジェクト
    known_projects: list[str]
    #: 管理者が参照できるプロジェクトの識別子と表示名の対応
    known_project_labels: NotRequired[dict[str, str]]
    #: 個人用プロジェクトの識別子
    personal_project: str
    #: 管理権限を持つ組織
    leads: list[str]
    #: 所属部署
    departments: list[str]
    #: 役職一覧
    titles: list[str]
    #: 全体管理者か
    admin: bool
    #: 対象利用者の識別子
    subject: str
    #: 利用プロジェクト一覧
    projects: list[str]
    #: 提供者として担当するプロジェクト
    owners: list[str]
    #: 監査担当者か
    auditor: bool
    #: 利用者が参照できる接続先
    targets: dict[str, VisibleTarget]
