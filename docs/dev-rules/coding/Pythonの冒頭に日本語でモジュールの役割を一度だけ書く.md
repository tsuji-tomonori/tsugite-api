# Pythonの冒頭に日本語でモジュールの役割を一度だけ書く

ルールID：`DEV-083` · [分野：コードの書き方・型](README.md)

## 対象

プロジェクト内の.pyと.pyiが対象で、テストを含む。配布成果物やキャッシュなどはファイル列挙から除外し、シバンは冒頭の説明に先行できるが、旧コメントや重複した英訳は代用しない。

## なぜ必要か

モジュールを開いたときに役割がすぐ分かり、複数の説明が別々に更新されて責務を誤認することを防ぐ。

## 判定ツール

Pythonの実装と型定義の冒頭に、役割を示す日本語のモジュール説明が一つだけある。

- `tests/architecture/core/test_packages.py::test_python_files_start_with_japanese_purpose`
- `tests/architecture/core/test_rule_checks.py::test_module_purpose_requires_one_japanese_docstring`
