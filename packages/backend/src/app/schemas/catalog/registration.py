"""商品の登録と編集の入力型を定義する。"""

import re
from typing import Annotated, Any

from pydantic import AfterValidator, Field, field_validator

from app.schemas.base import Input
from app.schemas.catalog.fields import AssetTag, Env
from app.schemas.catalog.offers import Offer


UUID_SLUG_PATTERN = r"^[0-9a-f]{32}$"


def reject_uuid_slug(value: str) -> str:
    if re.fullmatch(UUID_SLUG_PATTERN, value):
        raise ValueError("UUIDと同じ形式のAPI識別名は指定できません")
    return value


ApiSlug = Annotated[
    str,
    Field(
        min_length=1,
        max_length=63,
        pattern=r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
        json_schema_extra={"not": {"pattern": UUID_SLUG_PATTERN}},
    ),
    AfterValidator(reject_uuid_slug),
]


#: APIのカタログ登録と編集に共通する項目
class ListingInput(Input):
    #: 提供プロジェクトの識別子
    owner: str = Field(min_length=1, max_length=63)
    #: 個人が責任を持つ場合の利用者識別子（未指定なら提供プロジェクト）
    responsible: str | None = Field(None, max_length=180)
    #: API名
    name: str = Field(min_length=1, max_length=120)
    #: APIの用途・概要
    summary: str = Field(min_length=1, max_length=1000)
    #: 商品を分類するタグ
    tags: list[AssetTag] = Field(default_factory=list[AssetTag], max_length=20)

    #: 環境別の接続先
    targets: dict[Env, str] = Field(min_length=1, max_length=3)
    #: 接続先APIの基底パス
    base_path: str = Field("", pattern=r"^(?:/[A-Za-z0-9_-]+)*$", max_length=300)
    #: 提供者が登録したOpenAPI仕様
    spec: dict[str, Any]
    #: 提供環境ごとの利用条件
    offers: dict[Env, Offer] | None = None
    #: 公開版の変更説明
    release_note: str = Field("", max_length=2000)

    @field_validator("tags")
    @classmethod
    def unique_tags(cls, tags: list[str]) -> list[str]:
        """入力順を保ち、同じタグを一件にまとめる。"""
        return list(dict.fromkeys(tags))


#: カタログに登録済みのAPIを編集する入力
class Register(ListingInput):
    #: 呼び出しURLで使うAPI識別名
    slug: ApiSlug | None = None


#: APIをカタログへ新規登録する入力
class NewListing(ListingInput):
    #: 並行提供を開始する公開済みの既存商品
    version_of: str | None = Field(None, min_length=1, max_length=32)
    #: 呼び出しURLで使う一意なAPI識別名
    slug: ApiSlug
