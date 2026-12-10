# ポータルのルートは共通のAWS接続関数を使う

ルールID：`DEV-006` · [分野：アーキテクチャ・責務](README.md)

## 対象

ポータルAPIルート配下のboto3クライアント・リソース・セッション生成が対象。共通接続関数の内部や他の配布単位まで禁止しない。

## なぜ必要か

ルートごとに接続を作ると、同じサービスでも一部だけ異なる接続設定が残る。

## 判定ツール

ポータルのルートからAWS SDKクライアントを直接生成せず、共通設定を使う。

- `tests/architecture/core/test_development_policy.py::test_routes_use_sdk_factory`
