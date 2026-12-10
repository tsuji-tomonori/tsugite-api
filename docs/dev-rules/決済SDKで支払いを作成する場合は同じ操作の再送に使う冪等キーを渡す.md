# 決済SDKで支払いを作成する場合は同じ操作の再送に使う冪等キーを渡す。

ルールID：`DEV-026`

## 判定ツール

- `tests/architecture/core/test_development_policy.py::test_payment_idempotency`
- `packages/tools/tests/test_dev_rules.py::test_rules_with_no_current_targets_detect_violations`
