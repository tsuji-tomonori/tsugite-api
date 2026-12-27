# 障害の操作列は実装テストに対応させ反例の確認までを必須CIで実行する

ルールID：`DEV-129` · [分野：形式検証・証跡の再生](README.md)

## 対象

リポジトリに登録された障害モデル、対応するQuintの操作列、状態観測とアサーションを含む実装テスト、Verifyのtable-contracts。手動の本番復旧演習は対象外。

## なぜ必要か

障害モデルだけ、またはテストの名前だけを残しても、障害の途中でデータが不整合になる実装を止められません。正しい遷移だけでなく、違反で失敗することも確認します。

## 判定ツール

各障害の操作列に実装テストがあり、全件の成功と不変条件の反例を必須CIで照合する。

- `tests/architecture/core/test_recovery_contracts.py::test_recovery_contracts`
- `tests/architecture/core/test_authorizer_rollback_contract.py::test_only_known_legacy_authorizer_expectation_is_adapted`
- `tests/architecture/core/test_authorizer_rollback_contract.py::test_unknown_authorizer_contract_is_not_accepted`
- `tests/architecture/core/test_recovery_contracts.py::test_interleaving_evidence`
- `tests/architecture/core/test_recovery_contracts.py::test_previous_deployment`
- `tests/architecture/core/test_recovery_contracts.py::test_release_evidence`
