# 表の形式検査・移行・CRUDが成功してから変更を通す

ルールID：`DEV-081` · [分野：API・データベース・性能](README.md)

## 対象

変更提案の必須table-contractsジョブで、表のモデル検査、移行の往復、CRUD観測、層間義務、索引計画の実行経路を照合する。本番データの変更や運用実績の測定は含まない。

## なぜ必要か

モデルだけが成功しても、実際の表を移行できなかったり更新結果が違ったりすれば配備後に障害になる。

## 判定ツール

全表のモデル検査、移行の往復とCRUD観測は必須とし、検査の失敗・中断・未実行を合格にしない。

- `tests/architecture/database/test_table_contracts.py::test_table_verification_blocks_merge`
- `tests/architecture/core/test_ci_scope.py::test_table_contract_failure_blocks_the_aggregate_job`
