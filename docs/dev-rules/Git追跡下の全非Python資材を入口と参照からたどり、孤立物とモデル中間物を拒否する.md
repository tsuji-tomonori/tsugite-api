# Git追跡下の全非Python資材を入口と参照からたどり、孤立物とモデル中間物を拒否する。

ルールID：`DEV-086`

## 判定ツール

- `tests/architecture/core/test_asset_reachability.py::test_all_non_python_files_have_consumers`
- `tests/architecture/core/test_asset_reachability.py::test_unreferenced_and_cyclic_resources_are_rejected`
- `tests/architecture/core/test_asset_reachability.py::test_model_intermediates_are_rejected_and_tool_inputs_remain`
