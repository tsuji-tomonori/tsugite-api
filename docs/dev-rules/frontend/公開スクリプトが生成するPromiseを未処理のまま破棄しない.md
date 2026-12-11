# 公開スクリプトが生成するPromiseを未処理のまま破棄しない

ルールID：`DEV-025` · [分野：画面・使いやすさ](README.md)

## 対象

公開JavaScriptで既知の非同期呼び出しや識別できるasync関数、then・finally等を単独の式として放置する場合が対象。同期式やテストは対象外。

## なぜ必要か

失敗が処理されないと利用者に状況が伝わらず、画面が待機したままになる。

## 判定ツール

公開スクリプトで生成したPromiseを未処理の式として破棄しない。

- `tests/architecture/frontend/test_development_rules.py::test_handled_promises`
- `tests/architecture/frontend/test_development_rules.py::test_public_javascript_handles_aggregated_promises`
