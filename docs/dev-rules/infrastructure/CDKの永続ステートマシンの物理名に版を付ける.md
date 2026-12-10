# CDKの永続ステートマシンの物理名に版を付ける

ルールID：`DEV-008` · [分野：インフラ・配備](README.md)

## 対象

インフラ配布コードのCDKステートマシンが対象。他リソースと論理IDは対象外。該当の実装がなければ対象なしとし、判定例は合成コードで確認する。

## なぜ必要か

同じ名前で定義を入れ替えると、どの版から処理を始めたか見分けにくい。

## 判定ツール

CDKで永続ステートマシンを追加する場合、物理名にバージョンを指定する。

- `tests/architecture/core/test_development_policy.py::test_workflow_version`
- `packages/tools/tests/test_dev_rules.py::test_rules_with_no_current_targets_detect_violations`
