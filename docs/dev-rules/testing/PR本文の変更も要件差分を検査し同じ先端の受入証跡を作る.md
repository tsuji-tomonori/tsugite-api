# PR本文の変更も要件差分を検査し同じ先端の受入証跡を作る

ルールID：`DEV-134` · [分野：テスト・品質・CI](README.md)

## 対象

VerifyとPR acceptanceでの件名・本文・比較元の扱い。本文編集だけの場合も含み、PR先端の検証結果と要件別証跡を結び付ける。

## なぜ必要か

説明だけを変えた際に検査を通さないと、機能追加や要件への影響について異なる記載のまま、古い証跡でマージできます。

## 判定ツール

PRの本文変更でも要件差分を検査し、同一コミットで受入テストの証跡を生成する。

- `tests/architecture/core/test_requirement_maintenance.py::test_pull_request_checks_requirements_and_evidence`
