# 画面とポータルAPIの機能間で循環参照を禁止する

ルールID：`DEV-004` · [分野：アーキテクチャ・責務](README.md)

## 対象

画面とポータルAPIそれぞれの機能別インポートが対象。同一機能内と両者をまたぐ全依存は対象外。配布時の画面の pages.* と完全修飾名は同じ機能として扱い、循環は実際のインポート順で示す。

## なぜ必要か

機能同士が互いの定義に頼ると、読み込み順で失敗し、一方を単独で変更しにくい。

## 判定ツール

画面とポータルAPIの機能間依存を検査し、循環があれば経路を報告する。

- `tests/architecture/core/test_development_policy.py::test_domain_import_graph`
- `packages/tools/tests/test_dev_rules.py::test_feature_graph_reports_cycle_in_dependency_order`
