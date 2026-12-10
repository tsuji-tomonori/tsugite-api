# 配布コードでは廃止対象の標準APIを現行のAPIに置き換える

ルールID：`DEV-046` · [分野：コードの書き方・型](README.md)

## 対象

配布Pythonの日時・非同期実行・ログ出力等で検査登録済みの廃止対象呼び出しが対象。標準ライブラリの廃止予定全体や外部ライブラリは対象外。

## なぜ必要か

古いAPIはPython更新で動かなくなり、タイムゾーンなど現行の契約とずれたままになる。

## 判定ツール

配布コードでは廃止対象の標準ライブラリAPIを使用しない。

- `tests/architecture/core/test_development_policy.py::test_deprecated_calls`
