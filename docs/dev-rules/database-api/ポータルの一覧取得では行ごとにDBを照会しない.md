# ポータルの一覧取得では行ごとにDBを照会しない

ルールID：`DEV-009` · [分野：API・データベース・性能](README.md)

## 対象

ポータルAPIルートの反復内にある既知のDB呼び出しを調べ、実行テストはカタログ取得を確認する。必要な行の一括取得は対象外。

## なぜ必要か

件数に比例してクエリが増えると、データが増えたときだけ一覧が遅くなり、DBの負荷も増える。

## 判定ツール

ポータルの一覧取得中に行ごとのDB照会を行わない。

- `tests/architecture/core/test_development_policy.py::test_loop_queries`
- `packages/backend/tests/test_catalog_tags.py::test_catalog_page_transfer`
