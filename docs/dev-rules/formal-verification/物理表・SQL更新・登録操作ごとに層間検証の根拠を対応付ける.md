# 物理表・SQL更新・登録操作ごとに層間検証の根拠を対応付ける

ルールID：`DEV-075` · [分野：形式検証・証跡の再生](README.md)

## 対象

設計から列挙する物理表、登録済みのSQL更新経路、OpenAPI非掲載を含む実登録ルートが対象。実装適合性の対象外とする操作は根拠を付けて分類し、外部システムの未登録操作は対象に含めない。

## なぜ必要か

OpenAPIの掲載項目だけを追うと、隠れた登録操作やDBの更新だけが形式仕様と照合されない場合がある。

## 判定ツール

全物理表・SQL更新経路・非OpenAPIを含む実登録操作を漏れなく分類し、実在する観測関数・メソッドを根拠に証跡を作る。

- `tests/architecture/database/test_refinement_evidence.py::test_all_tables_writes_and_routes_have_refinement_obligations`
- `tests/architecture/database/test_refinement_evidence.py::test_refinement_evidence_rejects_removed_observations`
- `tests/architecture/database/test_operation_contract.py::test_queries_keep_sample_result_sets`
- `tests/architecture/database/test_operation_contract.py::test_operation_requires_own_commit`
- `tests/architecture/database/test_operation_contract.py::test_operation_rejects_forbidden_access`
- `tests/architecture/database/test_operation_contract.py::test_administrator_storage_guards`
- `tests/architecture/database/test_operation_contract.py::test_target_confines_identity_and_environment`
- `tests/architecture/database/test_migration_resumption.py::test_saved_rows_and_conversion`
- `tests/architecture/database/test_migration_resumption.py::test_migration_evidence_requires_both_edges`
- `tests/architecture/database/test_sql_proofs.py::test_sql_translation`
- `tests/architecture/database/test_sql_proofs.py::test_sql_database_examples`
- `tests/architecture/database/test_sql_proofs.py::test_sql_receipts`
- `tests/architecture/database/test_operation_contract.py::test_read_result_projection`
