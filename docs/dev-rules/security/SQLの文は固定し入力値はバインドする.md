# SQLの文は固定し入力値はバインドする

ルールID：`DEV-019` · [分野：認証・認可・データ保護](README.md)

## 対象

配布Python、DB移行、サンプル商品の生SQLが対象。一部の移行・共通ラッパーは生SQL呼び出しの構文検査のみ例外。通常のORM操作は区別する。

## なぜ必要か

問い合わせの構造と入力を分けることで、入力が問い合わせ文の一部として解釈されるのを防ぐ。

## 判定ツール

SQLの値はバインドし、動的に構成したSQL文字列を実行しない。

- `tests/architecture/database/test_sql_injection.py::test_sql_strings_are_parameterized`
- `tests/architecture/database/test_sql_injection.py::test_raw_sql_uses_fixed_templates`
