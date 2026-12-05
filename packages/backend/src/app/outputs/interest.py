"""商品の利用状況と利用履歴の応答型を定義する。"""

from datetime import datetime
from typing import TypedDict


#: 商品ごとの利用状況
class AssetInterest(TypedDict):
    #: 商品識別子
    id: str
    #: 商品名
    name: str
    #: 商品詳細の閲覧回数
    views: int
    #: 商品詳細の閲覧人数
    visitors: int
    #: 商品を結果に含むチャット検索回数
    searches: int


#: 個別の利用記録
class InterestEntry(TypedDict):
    #: 利用者識別子
    subject: str
    #: 利用者名
    name: str
    #: 利用日時
    at: datetime
    #: 利用の種類
    kind: str
    #: 利用時点の所属プロジェクト
    projects: list[str]
    #: 検索時の質問
    question: str


#: 商品利用状況の集計
class InterestReport(TypedDict):
    #: 選択できる組織
    scopes: dict[str, str]
    #: 現在の集計範囲
    scope: str
    #: 集計開始日時
    start: datetime
    #: 集計終了日時
    end: datetime
    #: 現在の登録人数
    registered: int
    #: 期間中の利用人数
    active: int
    #: 商品別の集計
    products: list[AssetInterest]
    #: 続きの商品があるか
    more_products: bool
    #: 選んだ商品の利用記録
    history: list[InterestEntry]
    #: 続きの利用記録があるか
    more_history: bool
    #: 集計対象の商品総数
    product_count: int
    #: 選んだ商品の履歴総件数
    history_count: int
