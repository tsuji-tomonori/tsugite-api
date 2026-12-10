# 配布Pythonの名前付き処理は関数宣言で定義する

ルールID：`DEV-051` · [分野：コードの書き方・型](README.md)

## 対象

配布Pythonのモジュール直下でlambdaを変数に直接代入する場合が対象。無名の短いコールバックとテストは同じ検査の対象外。

## なぜ必要か

関数宣言にすれば処理名と責務を明示でき、トレースや文書から定義を探しやすい。

## 判定ツール

配布コードの名前付き処理はlambdaの代入を避けて関数宣言で定義する。

- `tests/architecture/core/test_development_policy.py::test_named_python_functions`
