# DB層からポータルのHTTP実装へ依存しない

ルールID：`DEV-102` · [分野：アーキテクチャ・責務](README.md)

## 対象

tsugite_db配下のアーキテクチャ解析で、appとその下位モジュールを依存に持たないことを確認する。DBを呼ぶ側からの参照や標準的なDBライブラリの利用は禁じない。

## なぜ必要か

永続化層がHTTPルーターに依存すると、移行やDB単体テストにもWebアプリの初期化が必要になる。

## 判定ツール

DB層はHTTPのルーターに依存しない。

- `tests/architecture/database/test_persistence.py::test_persistence_has_no_http_dependencies`
