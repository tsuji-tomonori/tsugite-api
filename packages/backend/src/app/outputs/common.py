"""複数の操作で使う登録・削除結果の型を定義する。"""

from typing import TypedDict


#: 登録した項目の識別子
class Identifier(TypedDict):
    #: 識別子
    id: str


#: 削除結果
class Deleted(TypedDict):
    #: 削除済みか
    deleted: bool
