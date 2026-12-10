# Git管理ファイルは用途別の許可された配置と形式に置く

ルールID：`DEV-049` · [分野：リポジトリ・依存関係](README.md)

## 対象

Gitに登録したパス、拡張子、通常ファイルのモードが対象。許可されたテスト資料は専用の場所に置き、未登録の作業ファイルとは区別する。

## なぜ必要か

テストや作業用資材が配布場所に混ざると不要な資材が公開され、配布物の再現もしにくい。

## 判定ツール

Gitに登録する通常ファイルの配置と拡張子を照合し、配布先へのテストや作業用資材の混入を検出する。

- `tests/architecture/core/test_layout.py::test_repository_file_layout`
- `tests/architecture/core/test_layout.py::test_layout_rejects_misplaced_files`
