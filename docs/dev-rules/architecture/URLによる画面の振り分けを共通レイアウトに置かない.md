# URLによる画面の振り分けを共通レイアウトに置かない

ルールID：`DEV-140` · [分野：アーキテクチャ・責務](README.md)

## 対象

フロントエンドの共通シェル。通知・ガイドへの画面リンクは許可し、URL別の描画分岐は機能の入口に委譲する。

## なぜ必要か

共通レイアウトが個別画面を知ると、画面追加のたびに共通部分を変更し、他画面まで壊す範囲が広がります。

## 判定ツール

共通レイアウトへのURL別の条件分岐を検出し、通知やガイドへのリンクを許可する。

- `tests/architecture/frontend/test_frontend_screens.py::test_shared_layout_delegates_route_dispatch`
