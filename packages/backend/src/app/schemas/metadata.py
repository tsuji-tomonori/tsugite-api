"""利用者属性を編集するための入力を定義する。"""

from typing import Annotated

from pydantic import Field, StringConstraints, field_validator

from app.schemas.base import Input
from app.schemas.catalog.fields import AssetTag


#: 利用者メタデータの項目設定
class MetadataSettings(Input):
    #: 画面に表示する項目名
    label: str = Field(min_length=1, max_length=120)
    #: 値の名称を全利用者に公開するか
    public_values: bool = False
    #: 兼務するメンバーを通じて値を閲覧できるリーダーの所属項目
    leader_field: str = Field("", max_length=63)


#: 商品の自動分類に使うメタデータ
class AssetTagDictionary(Input):
    #: 編集対象の版番号
    revision: int = Field(default=0, ge=0)
    #: 提供者が辞書にない商品タグを追加できるか
    allow_custom: bool = True
    #: タグ名とその説明・代表語の対応
    definitions: dict[
        AssetTag, Annotated[str, StringConstraints(min_length=1, max_length=300, pattern=r"^[^\r\n]+$")]
    ] = Field(max_length=64)

    @field_validator("definitions", mode="before")
    @classmethod
    def distinct_names(cls, value):
        if isinstance(value, dict) and len({str(name).strip() for name in value}) != len(value):
            raise ValueError("タグ名が重複しています")
        if isinstance(value, dict) and any("｜" in str(name) for name in value):
            raise ValueError("タグ名には全角の区切り文字を使えません")
        return value
