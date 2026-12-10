# DB層はHTTPのルーターに依存しない。

ルールID：`DEV-102`

## 判定ツール

- `tests/architecture/database/test_persistence.py::test_persistence_has_no_http_dependencies`
