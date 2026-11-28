"""利用者属性を編集するための入力を定義する。"""

from pydantic import Field

from app.schemas.base import Input


#: 利用者メタデータの項目設定
class MetadataSettings(Input):
    #: 画面に表示する項目名
    label: str = Field(min_length=1, max_length=120)
    #: 値の名称を全利用者に公開するか
    public_values: bool = False
    #: 兼務するメンバーを通じて値を閲覧できるリーダーの所属項目
    leader_field: str = Field("", max_length=63)
