"""トークンの発行と交換の応答型を定義する。"""

from typing import Literal, TypedDict

from app.outputs.keys import KeyMetadata


#: 短期アクセストークンと期限
class Token(TypedDict):
    #: アクセストークン
    access_token: str
    #: トークンの種類
    token_type: Literal[
        #: ベアラートークン
        "Bearer",
    ]
    #: 有効期限までの秒数
    expires_in: int
    #: 更新可能になるまでの秒数
    refresh_after: int
    #: 有効期限（UNIX秒）
    expires_at: int
    #: 更新可能になる時刻（UNIX秒）
    refresh_at: int


#: OAuthトークン交換の応答
class ExchangedToken(Token):
    #: 交換して発行したトークンの種類
    issued_token_type: str


#: OAuthトークン交換のエラー応答
class TokenExchangeError(TypedDict):
    #: エラーを識別するコード
    error: str
    #: 利用者向けのエラーの説明
    error_description: str


#: クライアント認証情報
class ClientCredential(TypedDict):
    #: クライアント識別子
    client_id: str
    #: クライアントシークレット
    client_secret: str


#: 発行した認証情報と短期トークン
class IssuedBearer(KeyMetadata, Token):
    pass


#: 発行した認証情報とクライアントシークレット
class IssuedClient(KeyMetadata, ClientCredential):
    pass
