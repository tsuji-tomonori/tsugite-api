# 追跡する非Python資材を実入口から参照できる状態にする

ルールID：`DEV-086` · [分野：リポジトリ・依存関係](README.md)

## 対象

Git追跡下の非Python資材を起動・ビルド・配備・テスト・生成の入口からたどる。中間形式モデルと、外から到達しない相互参照の集合を許さない。必要なロックファイルや入口、未追跡の作業物とは区別する。

## なぜ必要か

使われない設定や生成物が残ると、利用者や開発者が古い入力を正本と取り違える。

## 判定ツール

Git追跡下の全非Python資材を入口と参照からたどり、孤立物とモデル中間物を拒否する。

- `tests/architecture/core/test_asset_reachability.py::test_all_non_python_files_have_consumers`
- `tests/architecture/core/test_asset_reachability.py::test_unreferenced_and_cyclic_resources_are_rejected`
- `tests/architecture/core/test_asset_reachability.py::test_model_intermediates_are_rejected_and_tool_inputs_remain`
