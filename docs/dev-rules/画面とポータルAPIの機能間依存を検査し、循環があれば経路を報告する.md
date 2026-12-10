# 画面とポータルAPIの機能間依存を検査し、循環があれば経路を報告する。

ルールID：`DEV-004`

## 判定ツール

- `tests/architecture/core/test_development_policy.py::test_domain_import_graph`
