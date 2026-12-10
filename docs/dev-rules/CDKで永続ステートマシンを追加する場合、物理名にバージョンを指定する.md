# CDKで永続ステートマシンを追加する場合、物理名にバージョンを指定する。

ルールID：`DEV-008`

## 判定ツール

- `tests/architecture/core/test_development_policy.py::test_workflow_version`
- `packages/tools/tests/test_dev_rules.py::test_rules_with_no_current_targets_detect_violations`
