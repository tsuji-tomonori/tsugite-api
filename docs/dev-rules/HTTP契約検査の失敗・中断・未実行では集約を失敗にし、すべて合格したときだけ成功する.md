# HTTP契約検査の失敗・中断・未実行では集約を失敗にし、すべて合格したときだけ成功する。

ルールID：`DEV-117`

## 判定ツール

- `tests/architecture/core/test_ci_scope.py::test_http_contract_failure_blocks_the_aggregate_job`
