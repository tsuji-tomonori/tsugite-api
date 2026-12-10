# API項目とDBカラムの業務和名を宣言元に記載する

ルールID：`DEV-094` · [分野：要件・設計書・操作ガイド](README.md)

## 対象

生成対象のAPI操作・項目・応答ヘッダーと登録DB表のカラム等を、Pythonの宣言コメントにある和名と照合する。別ファイルや手書きした生成文書を代わりの出典にしない。

## なぜ必要か

設計・OpenAPI・DB定義で同じ業務対象を同じ名前で読めれば、レビュー時に項目と処理の対応を取り違えにくい。

## 判定ツール

全API項目とDBカラムに業務用の和名がある。

- `tests/architecture/tools/test_design_sources.py::test_business_names_cover_every_operation_field_and_database_column`
- `tests/architecture/tools/test_design_sources.py::test_non_python_source_cannot_supply_business_names`
- `tests/architecture/tools/test_design_sources.py::test_editing_declaration_comments_changes_openapi_and_design_pages`
