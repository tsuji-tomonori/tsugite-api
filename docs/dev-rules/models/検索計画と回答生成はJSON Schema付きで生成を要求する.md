# 検索計画と回答生成はJSON Schema付きで生成を要求する

ルールID：`DEV-053` · [分野：モデル・エージェント](README.md)

## 対象

検索計画・回答生成のワーカーから推論への要求が対象。合成応答で必須項目、列挙値、余分な項目の禁止を確認する。埋め込みや実推論品質は対象外。

## なぜ必要か

構造が一定でなければ、検索先や参照する手順をアプリケーションが安定して解釈できない。

## 判定ツール

検索計画と回答生成にJSON Schemaを指定する。

- `packages/model/tests/test_required_model.py::test_generation_workers_request_reproducible_schema_constrained_output`
