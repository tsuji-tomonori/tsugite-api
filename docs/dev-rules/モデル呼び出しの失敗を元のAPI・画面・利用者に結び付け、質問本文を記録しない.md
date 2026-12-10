# モデル呼び出しの失敗を元のAPI・画面・利用者に結び付け、質問本文を記録しない。

ルールID：`DEV-032`

## 判定ツール

- `packages/backend/tests/test_request_logs.py::test_model_worker_error_has_request_context`
