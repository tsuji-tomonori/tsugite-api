"""通知と既読状態の応答型を定義する。"""

from datetime import datetime
from typing import NotRequired, TypedDict


#: 通知の既読登録結果
class Read(TypedDict):
    #: 既読にしたか
    read: bool


#: 未読通知の件数
class Unread(TypedDict):
    #: 未読通知件数
    unread: int


#: 通知ベルに表示する件数
class Badge(Unread):
    #: 現在の閲覧者が判断、回答または確認できるタスクの件数
    actionable: int


#: 受信通知の明細
class Notice(TypedDict):
    #: 通知に関連する商品（設定時のみ）
    asset_id: NotRequired[str]
    #: 通知の識別子
    id: str
    #: 通知の件名
    title: str
    #: 通知本文
    body: str
    #: 通知先プロジェクトの識別子
    project: str
    #: 通知の送信者
    sender: str
    #: 通知の送信日時
    at: datetime
    #: この通知が未読か
    unread: bool


#: 受信通知一覧
class Inbox(Unread):
    #: 受信した通知の明細
    items: list[Notice]
    #: 閲覧範囲内の通知総件数
    total: int
