# 配布SQLのSELECT句には必要な列を明記する

ルールID：`DEV-010` · [分野：API・データベース・性能](README.md)

## 対象

配布PythonのSQLリテラルで全列を表すSELECTのワイルドカードが対象。件数集計やSELECT句以外の記号は対象外。

## なぜ必要か

全列を取得すると不要な転送が増え、後から追加した列にも意図せず依存する。

## 判定ツール

本番に配布するSQLのSELECT句で全列をワイルドカード指定しない。

- `tests/architecture/core/test_development_policy.py::test_sql_projection`
