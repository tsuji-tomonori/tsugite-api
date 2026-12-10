# サンプルAPIの商品ごとにルートと入出力モデルと公開OpenAPIを一対一でそろえる

ルールID：`DEV-158` · [分野：API・データベース・性能](README.md)

## 対象

サンプルAPIの各商品を表すルート、モデルと生成公開仕様。共通モデルやパッケージの内部補助ファイルは商品として数えない。

## なぜ必要か

商品に対応する仕様や入出力モデルが欠けると、利用者が公開仕様に従っても実際のAPIを正しく呼び出せません。

## 判定ツール

商品ごとにルート、入出力モデル、公開用OpenAPIが一対一で対応する。

- `tests/architecture/sample_api/test_products.py::test_each_product_has_a_published_contract`
