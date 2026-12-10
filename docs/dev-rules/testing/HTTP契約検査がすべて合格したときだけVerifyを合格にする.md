# HTTP契約検査がすべて合格したときだけVerifyを合格にする

ルールID：`DEV-117` · [分野：テスト・品質・CI](README.md)

## 対象

VerifyのHTTP契約ジョブとその結果を読む集約ジョブ。失敗、中断、スキップを含む。

## なぜ必要か

契約検査を完了していないのに合格にすると、OpenAPIに記した値やエラーと実際の応答が異なる変更を取り込めてしまいます。

## 判定ツール

HTTP契約検査の失敗・中断・未実行では集約を失敗にし、すべて合格したときだけ成功する。

- `tests/architecture/core/test_ci_scope.py::test_http_contract_failure_blocks_the_aggregate_job`
