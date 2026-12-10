# 既存の履歴の使い回しを拒否し、同じPRで追記した日付と理由だけを受け付ける。

ルールID：`DEV-132`

## 判定ツール

- `tests/architecture/core/test_requirement_maintenance.py::test_changed_item_requires_new_reason`
