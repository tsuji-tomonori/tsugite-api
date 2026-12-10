# 主要な公開操作のOpenAPI識別子と実装ファイルを対応させる

ルールID：`DEV-110` · [分野：API・データベース・性能](README.md)

## 対象

catalog、me、register、detail、publish、apply、requests、decide、auditの固定識別子と、機能分類配下の同名実装を照合する。すべての補助ルートや非公開操作に同名ファイルを要求しない。

## なぜ必要か

固定IDが消えると仕様から操作実装をたどれなくなり、生成資料や検証の参照が壊れる。

## 判定ツール

公開操作のOpenAPI IDと実装が対応する

- `tests/architecture/backend/test_routes.py::test_published_operations_have_stable_ids`
