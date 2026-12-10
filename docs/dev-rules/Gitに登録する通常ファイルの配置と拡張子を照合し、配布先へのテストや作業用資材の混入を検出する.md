# Gitに登録する通常ファイルの配置と拡張子を照合し、配布先へのテストや作業用資材の混入を検出する。

ルールID：`DEV-049`

## 判定ツール

- `tests/architecture/core/test_layout.py::test_repository_file_layout`
- `tests/architecture/core/test_layout.py::test_layout_rejects_misplaced_files`
