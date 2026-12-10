# 配布Pythonに空の例外処理を残さない

ルールID：`DEV-024` · [分野：コードの書き方・型](README.md)

## 対象

配布Pythonでpassや定数記述だけの例外節が対象。回復結果、記録、再送出等がある処理やテストは対象外。

## なぜ必要か

例外を無言で無視すると、途中で失敗して欠けた状態を正常として使ってしまう。

## 判定ツール

配布するPythonコードに空の例外処理を残さない。

- `tests/architecture/core/test_development_policy.py::test_empty_exception_handlers`
