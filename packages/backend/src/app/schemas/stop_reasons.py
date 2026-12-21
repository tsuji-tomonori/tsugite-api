"""停止の確定理由と、限定閲覧時の応答を定義する。"""

from typing import Annotated, Literal, TypedDict

from pydantic import StringConstraints

from app.schemas.base import Input

StopTarget = Literal["asset", "unit"]


#: 停止を確定するときに人が入力した理由
class StopReasonInput(Input):
    #: 既存呼び出しとの互換のため省略できる、空白を除いた停止理由
    stop_reason: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)] | None
    ) = None


#: 管理・監査を許可された対象の停止理由
class StopReasonReading(TypedDict):
    #: 確定した停止理由。以前の記録に理由がなければnull
    stop_reason: str | None
