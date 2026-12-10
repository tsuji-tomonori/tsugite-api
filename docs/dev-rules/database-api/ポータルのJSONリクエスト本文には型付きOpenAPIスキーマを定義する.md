# ポータルのJSONリクエスト本文には型付きOpenAPIスキーマを定義する

ルールID：`DEV-017` · [分野：API・データベース・性能](README.md)

## 対象

生成したポータルOpenAPIのapplication/jsonリクエスト本文が対象。型、参照、組合せのいずれかを求める。非JSON・応答・本文なしは対象外。

## なぜ必要か

入力の構造を明示しないと、利用側とサーバーの型や必須項目の解釈が連携時にずれる。

## 判定ツール

ポータルのJSONリクエストボディに型を明記したOpenAPIスキーマがある。

- `tests/architecture/core/test_development_policy.py::test_body_schema`
