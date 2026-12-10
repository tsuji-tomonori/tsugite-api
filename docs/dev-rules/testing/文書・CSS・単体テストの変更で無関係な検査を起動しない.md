# 文書・CSS・単体テストの変更で無関係な検査を起動しない

ルールID：`DEV-114` · [分野：テスト・品質・CI](README.md)

## 対象

Verifyの差分計画。PR執筆用ファイル、フロントのCSS、各パッケージの単体テストを個別に変更した場合。カバレッジキャッシュがない場合も含む。

## なぜ必要か

キャッシュがないだけでCDK合成や別パッケージの検査まで起動すると待ち時間が増えます。CSSに必要なブラウザー検査と、無関係な検査を分けます。

## 判定ツール

PR説明・CSS・各層のテスト変更で、キャッシュがなくても無関係な層やCDKを起動しない。

- `tests/architecture/core/test_ci_scope.py::test_verify_skips_unrelated_packages_even_without_coverage`
