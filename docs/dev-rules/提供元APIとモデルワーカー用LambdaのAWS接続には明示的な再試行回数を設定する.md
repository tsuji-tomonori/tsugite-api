# 提供元APIとモデルワーカー用LambdaのAWS接続には明示的な再試行回数を設定する。

ルールID：`DEV-027`

## 判定ツール

- `tests/architecture/core/test_development_policy.py::test_external_retry_policy`
