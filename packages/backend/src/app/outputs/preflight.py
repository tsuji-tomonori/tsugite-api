"""商品編集と承認フローの事前確認結果を定義する。"""

from typing import TypedDict


#: 編集案を保存した場合の影響
class ChangePreview(TypedDict):
    #: 環境別に終了する利用権と審査中申請の件数
    environments: dict[str, dict[str, int]]
    #: 追加する操作と構成要素
    added: list[str]
    #: 削除する操作と構成要素
    removed: list[str]
    #: 変更する操作と構成要素
    changed: list[str]
    #: 削除操作と追加必須入力
    warnings: list[str]
    #: 定義全体の変更有無
    definition_changed: bool


#: 試行した段階の対象判定と承認候補
class TrialStage(TypedDict):
    #: 申請直後の状態
    state: str
    #: 閲覧できる候補の表示名
    recipients: list[str]
    #: 閲覧範囲外の候補者数
    undisclosed: int
