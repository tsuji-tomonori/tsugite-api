"""HTTPエラーと入力検証エラーの応答型を定義する。"""

from typing import Literal, NotRequired, TypedDict


#: サーバー内部のエラー
class InternalServerError(TypedDict):
    #: 問い合わせ用のエラー分類
    error_code: Literal["INTERNAL_ERROR"]
    #: 利用者に表示するエラー内容
    detail: str


#: HTTPエラーの内容
class ErrorDetail(TypedDict):
    #: 利用者に表示するエラー内容
    detail: str


# FastAPIが生成する標準422応答の型。出力する項目と必須条件はFastAPIのスキーマに従う。
#: 入力エラーの項目別明細
class ValidationError(TypedDict):
    #: 入力エラーの発生箇所
    loc: list[str | int]
    #: 入力エラーの説明
    msg: str
    #: 入力エラーの分類コード
    type: str
    #: エラーになった入力値
    input: NotRequired[object]
    #: 入力エラーの補足情報
    ctx: NotRequired[dict[str, object]]


#: リクエスト入力エラー
class HTTPValidationError(TypedDict):
    #: 入力エラーの明細一覧
    detail: list[ValidationError]
