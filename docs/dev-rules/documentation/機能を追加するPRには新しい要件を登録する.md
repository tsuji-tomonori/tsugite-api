# 機能を追加するPRには新しい要件を登録する

ルールID：`DEV-131` · [分野：要件・設計書・操作ガイド](README.md)

## 対象

ブランチ名、PRの件名・本文、コミットのいずれかが機能追加を示す変更。単なる内部修正には新規要件を求めない。

## なぜ必要か

コードだけで機能を増やすと、利用者向けの約束とそれを確認する受入試験がないまま配備することになります。

## 判定ツール

ブランチ、PR件名・本文、コミットのいずれかで示された機能追加には新規要件を求める。

- `tests/architecture/core/test_requirement_maintenance.py::test_feature_signals_require_new_item`
