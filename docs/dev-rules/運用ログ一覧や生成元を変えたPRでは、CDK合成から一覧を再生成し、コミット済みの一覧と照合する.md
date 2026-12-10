# 運用ログ一覧や生成元を変えたPRでは、CDK合成から一覧を再生成し、コミット済みの一覧と照合する。

ルールID：`DEV-169`

## 判定ツール

- `tests/architecture/core/test_ci_scope.py::test_log_inventory_freshness_runs_when_its_inputs_change`
