# 個別のlint抑止にはルール番号と理由を明記する

ルールID：`DEV-042` · [分野：コードの書き方・型](README.md)

## 対象

パッケージ配下のPythonにあるnoqaコメントが対象。コード番号と同じ行または直前の説明を求める。設定全体や他言語は対象外。

## なぜ必要か

何の警告をなぜ許したか分からないと、不要な抑止が残り、本来通知すべき別の問題も隠れる。

## 判定ツール

個別のlint抑止には対象コードと理由を記載する。

- `tests/architecture/core/test_development_policy.py::test_lint_suppression_reason`
- `packages/tools/tests/test_dev_rules.py::test_lint_suppression_requires_explanation_text`
