# 厳格型検査のDBモデルではAnyと強制キャストを使わない

ルールID：`DEV-040` · [分野：コードの書き方・型](README.md)

## 対象

配布DBモデルのPythonにあるtyping・typing_extensions由来のAny・castが対象。他パッケージ、テストや型推論の全結果は対象外。

## なぜ必要か

永続化する型が曖昧だと、実データとAPIの要求値のずれを型検査が見つけられない。

## 判定ツール

厳格型検査対象のDBモデルで明示的なAnyと強制キャストを使用しない。

- `tests/architecture/core/test_development_policy.py::test_strict_boundary_types`
