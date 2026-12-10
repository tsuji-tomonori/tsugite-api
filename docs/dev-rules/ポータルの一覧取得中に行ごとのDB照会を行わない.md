# ポータルの一覧取得中に行ごとのDB照会を行わない。

ルールID：`DEV-009`

## 判定ツール

- `tests/architecture/core/test_development_policy.py::test_loop_queries`
- `packages/backend/tests/test_catalog_tags.py::test_catalog_page_transfer`
