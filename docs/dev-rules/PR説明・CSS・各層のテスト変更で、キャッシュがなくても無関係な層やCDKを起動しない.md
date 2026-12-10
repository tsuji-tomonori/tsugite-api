# PR説明・CSS・各層のテスト変更で、キャッシュがなくても無関係な層やCDKを起動しない。

ルールID：`DEV-114`

## 判定ツール

- `tests/architecture/core/test_ci_scope.py::test_verify_skips_unrelated_packages_even_without_coverage`
