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
    #: 任意属性の当該値の名称が全利用者に公開されているか
    public_value: NotRequired[bool]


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


#: 組織移管の確定票
class UnitTransferReceipt(TypedDict):
    """同じ移管トランザクションで確定させた対象と件数。"""

    #: 移管元の識別子
    source: str
    #: 移管先の識別子
    destination: str
    #: 確定時点の移管先の内部直接所属人数
    internal_members: int
    #: 移管で更新した提供商品の件数
    moved_products: int
    #: 移管で更新した承認済み利用権の件数
    moved_approved_grants: int


#: 組織の移管結果
class UnitTransferResult(TypedDict):
    """従来の削除済み応答と、初回の確定時だけ利用できる受領票。"""

    #: 移管元を廃止したか
    removed: bool
    #: 初回確定で記録した結果
    receipt: NotRequired[UnitTransferReceipt]


#: 所属の解除結果
class Removed(TypedDict):
    #: 所属を解除したか
    removed: bool
