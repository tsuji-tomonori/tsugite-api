# コンパイルキャッシュの有無によらず合成・AWS検証を実行し、バックエンド単体を独立ジョブで一度だけ実行する。

ルールID：`DEV-120`

## 判定ツール

- `tests/architecture/core/test_ci_scope.py::test_native_cache_and_backend_parallelism_keep_required_checks`
