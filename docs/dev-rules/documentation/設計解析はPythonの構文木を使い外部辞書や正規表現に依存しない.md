# 設計解析はPythonの構文木を使い外部辞書や正規表現に依存しない

ルールID：`DEV-091` · [分野：要件・設計書・操作ガイド](README.md)

## 対象

設計書生成・API和名・DB和名の入口と、別名や相対インポートも含めて到達するローカルの解析補助が対象。実行時の境界や所定のPython読取・生成物整理は規定の例外で、リポジトリ全域への一律禁止ではない。

## なぜ必要か

書式や改行の違いで取れる項目が変わると、設計書の欠落を見逃す。別辞書に情報が分散するとソースと掲載版がずれる。

## 判定ツール

設計解析とその補助モジュールで外部辞書の読み込みと正規表現を検出する。

- `tests/architecture/tools/test_design_sources.py::test_design_analysis_uses_only_python_sources_and_syntax_trees`
- `tests/architecture/tools/test_design_sources.py::test_analysis_policy_follows_renamed_helpers_and_relative_imports`
