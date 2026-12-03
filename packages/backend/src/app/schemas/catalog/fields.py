"""商品登録と利用申請に共通する値の型を定義する。"""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

Env = Literal[
    #: 検証環境
    "sandbox",
    #: 準本番環境
    "staging",
    #: 本番環境
    "production",
]


AssetTag = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=40, pattern=r"^[^,、，\r\n]+$"),
]


FieldLabel = Annotated[str, Field(min_length=1, max_length=100)]


Answer = Annotated[str, Field(min_length=1, max_length=500)]
