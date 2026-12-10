# Markdown文書の表題に日本語で目的を書く

ルールID：`DEV-123` · [分野：要件・設計書・操作ガイド](README.md)

## 対象

リポジトリのMarkdown文書。PR本文のひな形は対象外とし、コード例中の見出しは文書の表題と数えない。

## なぜ必要か

目次やファイルを開いた時点で何の文書か分からないと、利用者が別の設計や手順を参照してしまいます。

## 判定ツール

要件・設計書・生成文書・各層の説明書は、日本語を含む表題で目的を示す。

- `tests/architecture/core/test_documents.py::test_markdown_documents_have_japanese_titles`
- `tests/architecture/core/test_rule_checks.py::test_document_checker_uses_title_outside_code_examples`
