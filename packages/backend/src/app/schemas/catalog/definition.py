"""商品定義の検証とタグ候補の型を定義する。"""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.catalog.fields import AssetTag


#: 商品編集画面から検証する定義
class DefinitionSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    #: YAMLまたはJSONの本文
    source: str = Field(max_length=500_000)
    #: JSONファイルとして選択されたか
    json_file: bool = False


#: 保存前に分類したい商品情報
class TagPreviewSource(DefinitionSource):
    #: 任意のOpenAPI本文
    source: str = Field(default="", max_length=500_000)
    #: 入力中のAPI名
    name: str = Field(default="", max_length=120)
    #: 入力中の用途・説明
    summary: str = Field(default="", max_length=1000)


#: 分類辞書に一致したタグ候補
class TagPreview(BaseModel):
    #: 関連度の高い順に並べた商品タグ
    tags: list[AssetTag]


#: 検証済みの商品定義
class DefinitionPreview(BaseModel):
    #: 商品に登録できる定義
    spec: dict[str, Any]
    #: 編集用のYAML本文
    yaml_text: str
    #: JSONから変換したか
    converted: bool
