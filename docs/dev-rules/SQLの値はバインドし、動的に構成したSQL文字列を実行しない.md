# SQLの値はバインドし、動的に構成したSQL文字列を実行しない。

ルールID：`DEV-019`

## 判定ツール

- `tests/architecture/database/test_sql_injection.py::test_sql_strings_are_parameterized`
- `tests/architecture/database/test_sql_injection.py::test_raw_sql_uses_fixed_templates`
