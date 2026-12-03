"""組織構成と所属の応答型を定義する。"""

from typing import NotRequired, TypedDict

from app.outputs.members import Person
from app.outputs.profile import MetadataField
from app.schemas.metadata import AssetTagDictionary


#: 部署・プロジェクトの登録情報
class Unit(TypedDict):
    #: この所属の商品利用状況を閲覧できる人
    interest_access: NotRequired[str]
    #: 部署・プロジェクトの識別子
    id: str
    #: 所属先を分類するメタデータのキー
    kind: str
    #: 部署・プロジェクト名
    name: str
    #: 親部署の識別子
    parent: str
    #: 組織の利用を停止中か
    stopped: bool


#: 利用者の所属情報
class Affiliation(Person):
    #: 部署・プロジェクトの識別子
    unit_id: str
    #: 役職名
    title: str
    #: 所属先の管理者か
    leader: bool
    #: 所属が有効か
    active: NotRequired[bool]


#: 組織構成と利用者の所属一覧
class Workspace(TypedDict):
    #: 管理者が編集できる商品タグの分類辞書
    product_tags: NotRequired[AssetTagDictionary]
    #: 設定可能なメタデータ項目
    metadata_fields: list[MetadataField]
    #: 全体管理者か
    admin: bool
    #: 部署・プロジェクトの一覧
    units: list[Unit]
    #: 管理権限を持つ組織
    leads: list[str]
    #: 自分が所属する組織
    my_units: list[str]
    #: 利用者と組織の所属関係
    memberships: list[Affiliation]
    #: 参照できる利用者
    users: list[Person]
    #: 役職一覧
    titles: list[str]


#: 所属の解除結果
class Removed(TypedDict):
    #: 所属を解除したか
    removed: bool
