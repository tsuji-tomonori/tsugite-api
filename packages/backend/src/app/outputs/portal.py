"""稼働確認とログイン設定の応答型を定義する。"""

from typing import TypedDict


#: サービスの稼働状態
class Health(TypedDict):
    #: サービスの稼働状態
    status: str


#: ポータルのログイン設定
class PortalConfig(TypedDict):
    #: デモ環境か
    demo: bool
    #: ログイン用ドメイン
    domain: str
    #: ユーザープールの認証API接続先
    identity_endpoint: str
    #: ポータルのログイン用クライアント識別子
    client_id: str


#: デモログインの認証結果
class DemoToken(TypedDict):
    #: アクセストークン
    access_token: str
