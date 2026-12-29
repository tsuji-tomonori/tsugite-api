# 開発要件の判定結果

検証コミット　`efe551ce67f077deb54b6862be69cebf3a6d9f6c`

各件数は今回実行したpytestのケース数です。

## DEV-001　ポータルの業務状態はドメイン層で変更する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_route_policy_declarations` → 合格 1 件

## DEV-002　画面からDBドライバー・ORM・永続化層への直接依存を禁止する

- `python -m pytest tests/architecture/core/test_dependencies.py::test_runtime_dependencies_respect_layer_boundaries` → 合格 1 件

## DEV-003　配布コードから他モジュールの非公開名を直接インポートしない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_private_imports` → 合格 1 件

## DEV-004　画面とポータルAPIの機能間で循環参照を禁止する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_domain_import_graph` → 合格 1 件
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_feature_graph_reports_cycle_in_dependency_order` → 合格 2 件

## DEV-005　配布単位を越える依存は許可された組み合わせに限る

- `python -m pytest tests/architecture/core/test_dependencies.py::test_runtime_dependencies_respect_layer_boundaries` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_boundary_checker_rejects_cross_layer_imports` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_boundary_checker_accepts_supported_collaboration` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_new_package_requires_layer_rules` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_relative_imports_resolve_with_original_line_numbers` → 合格 1 件

## DEV-006　ポータルのルートは共通のAWS接続関数を使う

- `python -m pytest tests/architecture/core/test_development_policy.py::test_routes_use_sdk_factory` → 合格 1 件

## DEV-007　配布するPython関数の分岐は65以下に収める

- `python -m pytest tests/architecture/core/test_development_policy.py::test_runtime_complexity` → 合格 1 件

## DEV-008　CDKの永続ステートマシンの物理名に版を付ける

- `python -m pytest tests/architecture/core/test_development_policy.py::test_workflow_version` → 適用対象なし（検査対象 0 件）
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_rules_with_no_current_targets_detect_violations` → 合格 1 件

## DEV-009　ポータルの一覧取得では行ごとにDBを照会しない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_loop_queries` → 合格 1 件
- `python -m pytest packages/backend/tests/test_catalog_tags.py::test_catalog_page_transfer` → 合格 1 件

## DEV-010　配布SQLのSELECT句には必要な列を明記する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_sql_projection` → 合格 1 件

## DEV-011　カタログと外部利用者名簿はページ単位で取得する

- `python -m pytest packages/backend/tests/test_catalog_tags.py::test_catalog_page_transfer` → 合格 1 件
- `python -m pytest packages/backend/tests/test_required_member_directory.py::test_external_directory_pagination` → 合格 1 件

## DEV-012　公開途中の失敗では変更を取り消し同じ申請を再試行できるようにする

- `python -m pytest packages/backend/tests/test_product_offers.py::test_publication_transaction_can_retry_after_failure` → 合格 3 件

## DEV-013　公開スクリプトのPromise一括実行を16件以下にする

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_bounded_promises` → 合格 1 件

## DEV-014　Pythonの外部HTTP接続と単発要求に有限のタイムアウトを指定する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_transport_timeout` → 合格 1 件

## DEV-015　HTTPハンドラー内で同期ファイル読み書きをしない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_handler_file_io` → 合格 1 件

## DEV-016　保護対象の操作に認可方針を割り当て専用経路でも権限検査を必須にする

- `python -m pytest packages/backend/tests/test_cedar_authorization.py::test_unbound_operation_fails_at_startup` → 合格 1 件
- `python -m pytest packages/backend/tests/test_cedar_authorization.py::test_routes_outside_cedar_have_dedicated_boundaries` → 合格 1 件

## DEV-017　ポータルのJSONリクエスト本文には型付きOpenAPIスキーマを定義する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_body_schema` → 合格 1 件

## DEV-018　アプリケーションログに認証情報と機微なパラメーターを出さない

- `python -m pytest packages/logging/tests/test_logging.py::test_identity_and_parameter_privacy` → 合格 1 件
- `python -m pytest tests/architecture/backend/test_session_logs.py::test_parameters_have_logging_policy` → 合格 1 件
- `python -m pytest tests/architecture/logging/test_contract.py::test_output_aliases_are_checked` → 合格 1 件

## DEV-019　SQLの文は固定し入力値はバインドする

- `python -m pytest tests/architecture/database/test_sql_injection.py::test_sql_strings_are_parameterized` → 合格 1 件
- `python -m pytest tests/architecture/database/test_sql_injection.py::test_raw_sql_uses_fixed_templates` → 合格 1 件

## DEV-020　配布ソースにGitの秘密検査が禁止する認証情報を含めない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_secrets_in_runtime` → 合格 1 件

## DEV-021　HTTPルートは設定モジュールを通して設定を取得する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_route_environment` → 合格 1 件

## DEV-022　画面にHTML文字列を直接挿入せず安全なDOM操作を使う

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_html_insertion` → 合格 1 件

## DEV-023　Pythonとブラウザーで文字列のコード実行を禁止する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_no_python_eval` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_javascript_evaluation` → 合格 1 件

## DEV-024　配布Pythonに空の例外処理を残さない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_empty_exception_handlers` → 合格 1 件

## DEV-025　公開スクリプトが生成するPromiseを未処理のまま破棄しない

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_handled_promises` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_public_javascript_handles_aggregated_promises` → 合格 1 件

## DEV-026　決済作成には同じ操作の再送で使う冪等キーを渡す

- `python -m pytest tests/architecture/core/test_development_policy.py::test_payment_idempotency` → 適用対象なし（検査対象 0 件）
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_rules_with_no_current_targets_detect_violations` → 合格 1 件

## DEV-027　提供元APIとモデルワーカーのAWS接続に再試行回数を明示する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_external_retry_policy` → 合格 3 件

## DEV-028　広く捕捉した例外を原因の記録なしに空の結果へ変えない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_broad_error_fallback` → 合格 1 件

## DEV-029　再実行される関数の文書・ウィンドウリスナーに解除条件を付ける

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_listener_lifetime` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_public_javascript_requires_listener_cleanup` → 合格 1 件

## DEV-030　チャットワーカーの起動失敗を保存し受付側へ例外を返す

- `python -m pytest packages/backend/tests/test_chat_jobs.py::test_worker_dispatch_failure_persists_retry_result` → 合格 2 件

## DEV-031　ブラウザー・API・モデルの重要度・操作指示・識別情報を共通化する

- `python -m pytest packages/logging/tests/test_logging.py::test_shared_record_levels_and_identifiers` → 合格 1 件

## DEV-032　モデル呼び出しの障害を元の要求に関連付け質問本文は記録しない

- `python -m pytest packages/backend/tests/test_request_logs.py::test_model_worker_error_has_request_context` → 合格 2 件

## DEV-033　画面コードのTailwindクラスに任意値を埋め込まない

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_no_arbitrary_utilities` → 合格 1 件

## DEV-034　画面固有CSSの配色・余白・文字サイズには共通トークンを使う

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_feature_design_tokens` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_feature_css_requires_tokens_for_named_colors` → 合格 1 件

## DEV-035　画面のボタンは操作の意図を指定した共通部品を使う

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_feature_buttons` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_portal_buttons_declare_their_intent` → 合格 1 件

## DEV-036　ポータルの重なり順には共通トークンを使う

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_stacking_tokens` → 合格 1 件

## DEV-037　共通操作ボタンには表示名またはアクセシブル名を付ける

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_button_labels` → 合格 1 件

## DEV-038　同じSVGパスは画面へ重複埋め込みせず共有する

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_unique_inline_icons` → 合格 1 件

## DEV-039　ダッシュボードは読込失敗と取得結果が空の場合を区別して表示する

- `python -m pytest packages/frontend/tests/test_required_monitoring.py::test_dashboard_retry_distinguishes_unavailable_summary_from_empty_personal_logs` → 合格 1 件

## DEV-040　厳格型検査のDBモデルではAnyと強制キャストを使わない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_strict_boundary_types` → 合格 1 件

## DEV-041　公開ブラウザースクリプトでts-ignoreを使わない

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_type_suppression` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_public_javascript_rejects_only_type_directive_comments` → 合格 1 件

## DEV-042　個別のlint抑止にはルール番号と理由を明記する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_lint_suppression_reason` → 合格 1 件
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_lint_suppression_requires_explanation_text` → 合格 1 件

## DEV-043　pytestのスキップ理由には追跡Issue番号を記載する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_skip_issue` → 合格 1 件
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_skip_issue_tracks_the_reason_argument` → 合格 1 件

## DEV-044　配布する具象処理に未実装例外を残さない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_placeholder` → 合格 1 件

## DEV-045　本番配布モジュールからテスト用モックライブラリを参照しない

- `python -m pytest tests/architecture/core/test_development_policy.py::test_test_doubles` → 合格 1 件
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_mock_import_rule_checks_full_module_names` → 合格 9 件

## DEV-046　配布コードでは廃止対象の標準APIを現行のAPIに置き換える

- `python -m pytest tests/architecture/core/test_development_policy.py::test_deprecated_calls` → 合格 1 件

## DEV-047　公開スクリプトは名前付きエクスポートを使う

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_named_exports` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_public_javascript_only_allows_named_exports` → 合格 1 件

## DEV-048　チャットジョブIDは受付・応答・照会・保存キーで同じ専用型を使う

- `python -m pytest tests/architecture/model/test_development_rules.py::test_chat_identifier_boundary` → 合格 1 件

## DEV-049　Git管理ファイルは用途別の許可された配置と形式に置く

- `python -m pytest tests/architecture/core/test_layout.py::test_repository_file_layout` → 合格 1 件
- `python -m pytest tests/architecture/core/test_layout.py::test_layout_rejects_misplaced_files` → 合格 1 件

## DEV-050　モデルの各配布モジュールに同じパッケージで実行する単体テストを置く

- `python -m pytest tests/architecture/core/test_development_policy.py::test_logic_has_package_tests` → 合格 1 件

## DEV-051　配布Pythonの名前付き処理は関数宣言で定義する

- `python -m pytest tests/architecture/core/test_development_policy.py::test_named_python_functions` → 合格 1 件

## DEV-052　推論SDKはモデルパッケージに集約し他の配布コードから直接参照しない

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_gateway` → 合格 1 件

## DEV-053　検索計画と回答生成はJSON Schema付きで生成を要求する

- `python -m pytest packages/model/tests/test_required_model.py::test_generation_workers_request_reproducible_schema_constrained_output` → 合格 2 件

## DEV-054　検索計画と回答生成は質問ごとの出力トークン予算を共有する

- `python -m pytest tests/architecture/model/test_development_rules.py::test_agent_generation_budget` → 合格 4 件

## DEV-055　検索エージェントの関数呼び出しで再帰を禁止する

- `python -m pytest tests/architecture/model/test_development_rules.py::test_agent_call_graph` → 合格 1 件

## DEV-056　検索エージェントは破壊的な操作候補を実行しない

- `python -m pytest packages/model/tests/test_required_model.py::test_no_permitted_search_target_skips_inference` → 合格 1 件

## DEV-057　生成ワーカーのシステム指示を役割名と内容のハッシュで識別する

- `python -m pytest tests/architecture/model/test_development_rules.py::test_prompt_version` → 合格 1 件

## DEV-058　配布コードのモデル取得元はモデル台帳から参照する

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_registry` → 合格 1 件

## DEV-059　モデル呼び出しの所要時間を成否にかかわらずミリ秒で記録する

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_latency` → 合格 1 件

## DEV-060　実装をプロジェクトのリンター設定に適合させる

- `python -m pytest tests/architecture/core/test_development_policy.py::test_lint` → 合格 1 件

## DEV-061　ソースの書式をプロジェクトのフォーマッターにそろえる

- `python -m pytest tests/architecture/core/test_development_policy.py::test_format` → 合格 1 件

## DEV-062　要件の観測先を実在する受入テストや形式ケースに対応付ける

- `python -m pytest tests/architecture/core/test_formal_contracts.py::test_formal_requirement_coverage` → 合格 1 件

## DEV-063　業務ルールの変更は対応するQuintの領域とケースに反映する

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_business_policy_requires_its_quint_domain` → 合格 1 件

## DEV-064　表示だけの方針には理由と実装テストを付ける

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_implementation_only_policy_requires_category_reason_and_test` → 合格 1 件

## DEV-065　形式モデルの変更理由は参照元の要件履歴に記録する

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_model_change_requires_referencing_history` → 合格 1 件

## DEV-066　削除した方針の変更を対応する形式ケースに反映する

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_removed_clause_requires_its_own_case_in_the_same_domain` → 合格 1 件

## DEV-067　再生した操作列では各状態遷移で変わる項目を観測する

- `python -m pytest packages/tools/tests/test_formal_trace_contract.py::test_formal_trace_requires_each_changed_step_to_be_observed` → 合格 1 件

## DEV-068　形式ケースに登録した実装再生先を証跡から欠かさない

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_deleted_test` → 合格 1 件

## DEV-069　実装再生で実行したアサーションを証跡に残す

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_assertion_removal` → 合格 1 件

## DEV-070　再生証跡に操作直後に観測した結果を残す

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_observation_removal` → 合格 1 件

## DEV-071　実装再生を定義された操作列の最後まで完走させる

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_truncated_trace` → 合格 1 件

## DEV-072　形式再生の証跡を検証対象と同じ実装コミットで作る

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_stale_commit` → 合格 1 件

## DEV-073　対象の有限モデルごとに証明ログを残す

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_omitted_proof` → 合格 1 件

## DEV-074　形式ケースをPython正本から同じ順序と内容で生成する

- `python -m pytest packages/tools/tests/test_formal_case_generation.py::test_python_case_generation_is_deterministic_and_direct` → 合格 1 件

## DEV-075　物理表・SQL更新・登録操作ごとに層間検証の根拠を対応付ける

- `python -m pytest tests/architecture/database/test_refinement_evidence.py::test_all_tables_writes_and_routes_have_refinement_obligations` → 合格 1 件
- `python -m pytest tests/architecture/database/test_refinement_evidence.py::test_refinement_evidence_rejects_removed_observations` → 合格 1 件
- `python -m pytest tests/architecture/database/test_operation_contract.py::test_queries_keep_sample_result_sets` → 合格 1 件
- `python -m pytest tests/architecture/database/test_operation_contract.py::test_operation_requires_own_commit` → 合格 1 件
- `python -m pytest tests/architecture/database/test_operation_contract.py::test_operation_rejects_forbidden_access` → 合格 1 件
- `python -m pytest tests/architecture/database/test_operation_contract.py::test_administrator_storage_guards` → 合格 1 件
- `python -m pytest tests/architecture/database/test_operation_contract.py::test_target_confines_identity_and_environment` → 合格 1 件
- `python -m pytest tests/architecture/database/test_migration_resumption.py::test_saved_rows_and_conversion` → 合格 1 件
- `python -m pytest tests/architecture/database/test_migration_resumption.py::test_migration_evidence_requires_both_edges` → 合格 1 件
- `python -m pytest tests/architecture/database/test_sql_proofs.py::test_sql_translation` → 合格 1 件
- `python -m pytest tests/architecture/database/test_sql_proofs.py::test_sql_database_examples` → 合格 1 件
- `python -m pytest tests/architecture/database/test_sql_proofs.py::test_sql_receipts` → 合格 1 件
- `python -m pytest tests/architecture/database/test_operation_contract.py::test_read_result_projection` → 合格 1 件

## DEV-076　層間検証の欠陥を対象テスト付きの必須変異として登録する

- `python -m pytest tests/architecture/database/test_refinement_evidence.py::test_required_refinement_mutations_are_executed_by_the_required_gate` → 合格 1 件
- `python -m pytest tests/architecture/database/test_defect_evidence.py::test_conflicting_product_edit` → 合格 1 件
- `python -m pytest tests/architecture/database/test_defect_evidence.py::test_only_target_assertion_kills_mutation` → 合格 1 件
- `python -m pytest tests/architecture/database/test_defect_evidence.py::test_required_defect_evidence` → 合格 1 件

## DEV-077　配備用のCedar認可ポリシーを公開OpenAPIから生成する

- `python -m pytest tests/architecture/tools/test_generated_files.py::test_generated_cedar_matches_openapi` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_generated_files.py::test_cedar_generation_reads_conditions_and_rejects_unknown_attributes` → 合格 1 件

## DEV-078　各保証を層間の検証義務と確認範囲に結び付ける

- `python -m pytest packages/tools/tests/test_cross_layer_refinement.py::test_cross_layer_guarantees_connect_models_and_implementation` → 合格 1 件
- `python -m pytest packages/tools/tests/test_obligation_inventory.py::test_inventory_lists_conditions_without_claims_and_rejects_invalid_registrations` → 合格 1 件
- `python -m pytest packages/tools/tests/test_obligation_inventory.py::test_current_inventory_keeps_both_existing_traces` → 合格 1 件
- `python -m pytest tests/architecture/core/test_decision_witness.py::test_authority_composition` → 合格 1 件
- `python -m pytest tests/architecture/core/test_decision_witness.py::test_example_independence` → 合格 1 件
- `python -m pytest tests/architecture/core/test_decision_witness.py::test_coverage_requires_real_inputs` → 合格 1 件
- `python -m pytest tests/architecture/core/test_decision_witness.py::test_shortened_case_keeps_approval` → 合格 1 件
- `python -m pytest tests/architecture/core/test_decision_witness.py::test_revoke_cannot_be_misattributed` → 合格 1 件
- `python -m pytest tests/architecture/core/test_proof_contracts.py::test_protected_statements` → 合格 1 件
- `python -m pytest tests/architecture/core/test_proof_contracts.py::test_proof_replay` → 合格 1 件
- `python -m pytest tests/architecture/core/test_proof_contracts.py::test_translation_refusal` → 合格 1 件

## DEV-079　各物理表に同名のQuint仕様を一つずつ置く

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_each_physical_table_has_one_model` → 合格 1 件

## DEV-080　関係テーブルの業務キーを保ち重複列を持たせない

- `python -m pytest tests/architecture/database/test_relational_design.py::test_tables_preserve_relational_keys` → 合格 1 件
- `python -m pytest tests/architecture/database/test_relational_design.py::test_relational_rules_detect_redundancy` → 合格 1 件

## DEV-081　表の形式検査・移行・CRUDが成功してから変更を通す

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_table_verification_blocks_merge` → 合格 1 件
- `python -m pytest tests/architecture/core/test_ci_scope.py::test_table_contract_failure_blocks_the_aggregate_job` → 合格 1 件

## DEV-082　PR本文・定期検証・配備で対象コミットの成功証跡を使う

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_release_policy_workflows` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_release.py::test_guide_publication_workflow` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_release.py::test_guide_requires_matching_deployment` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_release.py::test_guide_activation_order` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_release.py::test_guide_upload_before_activation` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_zip.py::test_guide_zip_source` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_zip.py::test_guide_zip_contents` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_zip.py::test_guide_zip_release` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_zip.py::test_guide_zip_latest` → 合格 1 件

## DEV-083　Pythonの冒頭に日本語でモジュールの役割を一度だけ書く

- `python -m pytest tests/architecture/core/test_packages.py::test_python_files_start_with_japanese_purpose` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_module_purpose_requires_one_japanese_docstring` → 合格 1 件

## DEV-084　単体テストのassertは観測結果を比較する

- `python -m pytest tests/architecture/core/test_packages.py::test_unit_assertions_check_observations` → 合格 1 件
- `python -m pytest tests/architecture/core/test_packages.py::test_unit_assertion_guard_rejects_no_observation` → 合格 1 件

## DEV-085　全パッケージの単体テストの行網羅率下限を90%以上にする

- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_coverage_floor` → 合格 1 件
- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_rejects_out_of_range_line_floor` → 合格 1 件

## DEV-086　追跡する非Python資材を実入口から参照できる状態にする

- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_all_non_python_files_have_consumers` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_unreferenced_and_cyclic_resources_are_rejected` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_model_intermediates_are_rejected_and_tool_inputs_remain` → 合格 1 件

## DEV-087　ローカル再利用ワークフロー・アクション・サンプルを実際の処理から使う

- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_local_actions_and_samples_have_consumers` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_reusable_workflows_require_reachable_callers` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_sample_references_require_real_input_operations` → 合格 1 件

## DEV-088　テストケースの先頭に簡潔な日本語の一文を書く

- `python -m pytest tests/architecture/core/test_case_descriptions.py::test_test_cases_have_japanese_descriptions` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_case_discovery_includes_async_class_methods` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_case_explanation_requires_one_japanese_sentence` → 合格 1 件

## DEV-089　起動手順と配備設定の掲載版を現在の入力から生成する

- `python -m pytest tests/architecture/core/test_document_sources.py::test_published_entrypoints_match_sources` → 合格 1 件

## DEV-090　公開文書に生成元を持たせ索引からたどれるようにする

- `python -m pytest tests/architecture/core/test_document_sources.py::test_documents_have_sources` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_project_discovery_includes_new_components` → 合格 1 件

## DEV-091　設計解析はPythonの構文木を使い外部辞書や正規表現に依存しない

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_design_analysis_uses_only_python_sources_and_syntax_trees` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_design_sources.py::test_analysis_policy_follows_renamed_helpers_and_relative_imports` → 合格 1 件

## DEV-092　コードとスタイルシートを構文に沿って解析する

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_project_tools_do_not_parse_source_files_with_regex` → 合格 1 件

## DEV-093　APIとDBの業務名を旧用語集や別辞書に置かない

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_design_source_directories_contain_no_sidecar_data` → 合格 1 件

## DEV-094　API項目とDBカラムの業務和名を宣言元に記載する

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_business_names_cover_every_operation_field_and_database_column` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_design_sources.py::test_non_python_source_cannot_supply_business_names` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_design_sources.py::test_editing_declaration_comments_changes_openapi_and_design_pages` → 合格 1 件

## DEV-095　関数とクラスの名前を共通英語語彙と命名規則にそろえる

- `python -m pytest tests/architecture/core/test_identifiers.py::test_python_identifiers_follow_vocabulary` → 合格 1 件
- `python -m pytest tests/architecture/core/test_identifiers.py::test_identifier_rules_detect_nested_and_async_declarations` → 合格 1 件
- `python -m pytest tests/architecture/core/test_identifiers.py::test_javascript_identifier_rules_use_python_vocabulary` → 合格 1 件

## DEV-096　Verifyで形式仕様と実装を照合し対象コミットの証跡を保存する

- `python -m pytest tests/architecture/core/test_formal_contracts.py::test_verify_runs_models_and_replays` → 合格 1 件

## DEV-097　操作ガイドの全手順を実画面の業務テストに対応付ける

- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_every_guide_step_has_an_operation_test` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_incomplete_guide_evidence_is_rejected` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_feature_guides_cover_their_acceptance_cases` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_guide_example_requires_the_operated_screen` → 合格 1 件

## DEV-098　画面の入力・必須表示・形式ケースを相互に一致させる

- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_inputs_have_model_cases` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_input_case_execution_is_required` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_skipped_editor_evidence_fails` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_input_model_rejects_bypasses` → 合格 1 件

## DEV-099　各パッケージをワークスペースに登録し固有のテストを備える

- `python -m pytest tests/architecture/core/test_packages.py::test_packages_have_collected_tests_and_metadata` → 合格 1 件
- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_requires_package_specific_architecture_tests` → 合格 1 件

## DEV-100　共通ログのwheelを外部依存のない独立した配布物にする

- `python -m pytest tests/architecture/logging/test_distribution.py::test_logging_library_is_standalone` → 合格 1 件

## DEV-101　推論モデルの役割と版を固定し重みをハッシュで識別する

- `python -m pytest tests/architecture/model/test_distribution.py::test_model_distributes_pinned_weights` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_model_checker_rejects_unpinned_weight` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_model_distribution_requires_all_three_roles` → 合格 1 件

## DEV-102　DB層からポータルのHTTP実装へ依存しない

- `python -m pytest tests/architecture/database/test_persistence.py::test_persistence_has_no_http_dependencies` → 合格 1 件

## DEV-103　画面は機能ごとに定義し画面同士を直接参照しない

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_portal_screens_keep_their_feature_boundaries` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_feature_can_compose_components` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_feature_requires_local_screen_declaration` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_shared_code_cannot_own_or_import_an_individual_screen` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_feature_cannot_depend_on_another_screen_or_the_shell` → 合格 1 件

## DEV-104　起動画面が参照する静的資材と配布元ファイルを一致させる

- `python -m pytest tests/architecture/frontend/test_public_assets.py::test_public_files_match_portal_references` → 合格 1 件

## DEV-105　登録済みの開発検査を成功させ未実行と失敗を証跡で区別する

- `python -m pytest packages/tools/tests/test_dev_rules.py::test_development_rule_results` → 合格 6 件

## DEV-106　開発ルールを欠番なく有効な検査と掲載ページに対応付ける

- `python -m pytest packages/tools/tests/test_dev_rules.py::test_development_rule_registration` → 合格 1 件

## DEV-107　検索エージェントを独立配布しジョブ保存はバックエンドに置く

- `python -m pytest tests/architecture/agent/test_distribution.py::test_agent_publishes_flat_worker_modules` → 合格 1 件

## DEV-108　Access関数のハンドラーを認証パッケージのwheelに含める

- `python -m pytest tests/architecture/api-auth/test_entrypoint.py::test_authorizer_handler_belongs_to_api_auth` → 合格 1 件

## DEV-109　編集・承認の試行ではデータを書き換えず本操作と同じ判定を使う

- `python -m pytest tests/architecture/backend/test_preflight.py::test_previews_use_read_only_decisions` → 合格 1 件

## DEV-110　主要な公開操作のOpenAPI識別子と実装ファイルを対応させる

- `python -m pytest tests/architecture/backend/test_routes.py::test_published_operations_have_stable_ids` → 合格 1 件

## DEV-111　FastAPIの業務ルートをAPI層に置き下位層から参照しない

- `python -m pytest tests/architecture/backend/test_routes.py::test_route_handlers_belong_to_api_layer` → 合格 1 件

## DEV-112　依存宣言を変更したパッケージと利用側の単体テストを実行する

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_workspace_dependency_changes_verify_consumers` → 合格 1 件

## DEV-113　配布単位をまたぐ依存先を変更したときは利用側の単体テストも実行する

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_imported_modules_verify_their_actual_consumers` → 合格 1 件

## DEV-114　文書・CSS・単体テストの変更で無関係な検査を起動しない

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_verify_skips_unrelated_packages_even_without_coverage` → 合格 1 件

## DEV-115　AWSエミュレーターは合成済みテンプレートを使いモデル定義の変更はCDKでも検証する

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_emulator_and_model_manifest_verify_deployment_inputs` → 合格 1 件

## DEV-116　Verifyは差分計画で選んだ検査だけを起動する

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_workflow_runs_expensive_steps_only_for_selected_outputs` → 合格 1 件

## DEV-117　HTTP契約検査がすべて合格したときだけVerifyを合格にする

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_http_contract_failure_blocks_the_aggregate_job` → 合格 1 件

## DEV-118　単体テストの計測後に行と分岐のカバレッジをパッケージごとに必須判定する

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_verify_enforces_package_unit_coverage` → 合格 1 件
- `python -m pytest packages/tools/tests/test_unit_coverage.py::test_a_successful_package_cannot_hide_another_packages_failure` → 合格 1 件

## DEV-119　同じPR先端のブラウザー試験を全分割集約してから受入を判定する

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_browser_shards_are_required_before_acceptance` → 合格 1 件

## DEV-120　キャッシュにかかわらず合成とAWS検証を実行しバックエンドの単体試験を別ジョブで一度だけ実行する

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_native_cache_and_backend_parallelism_keep_required_checks` → 合格 1 件
- `python -m pytest packages/tools/tests/test_ci_scope.py::test_parallel_package_reports_are_combined_without_rerunning` → 合格 1 件

## DEV-121　通信と永続化は担当するアダプター層に置く

- `python -m pytest tests/architecture/core/test_dependencies.py::test_io_adapters_stay_in_their_layer` → 合格 1 件

## DEV-122　執筆手順の参照先と実行コマンドを有効に保ち要件のひな形を読み込めるようにする

- `python -m pytest tests/architecture/core/test_document_sources.py::test_authoring_links_and_template` → 合格 1 件

## DEV-123　Markdown文書の表題に日本語で目的を書く

- `python -m pytest tests/architecture/core/test_documents.py::test_markdown_documents_have_japanese_titles` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_document_checker_uses_title_outside_code_examples` → 合格 1 件

## DEV-124　全要件のIDと本文を索引と同じ形式と語彙にそろえる

- `python -m pytest tests/architecture/core/test_documents.py::test_requirements_follow_the_project_vocabulary` → 合格 1 件

## DEV-125　有効な入口から呼ばれないローカル関数の相互再帰を残さない

- `python -m pytest tests/architecture/core/test_python_usage.py::test_local_cycles_and_registered_functions` → 合格 1 件

## DEV-126　動的な参照やテストだけで使われる関数を未使用のエラーにしない

- `python -m pytest tests/architecture/core/test_python_usage.py::test_dynamic_and_test_only_findings` → 合格 1 件

## DEV-127　別名参照を定義元に結び付け孤立したモジュール間の循環を要レビューとする

- `python -m pytest tests/architecture/core/test_python_usage.py::test_private_imports_respect_owner_and_reachability` → 合格 1 件

## DEV-128　差分で新しく孤立した関数だけを報告し既存警告の行移動は報告しない

- `python -m pytest tests/architecture/core/test_python_usage.py::test_git_diff_reports_only_newly_isolated_functions` → 合格 1 件

## DEV-129　障害の操作列は実装テストに対応させ反例の確認までを必須CIで実行する

- `python -m pytest tests/architecture/core/test_recovery_contracts.py::test_recovery_contracts` → 合格 1 件
- `python -m pytest tests/architecture/core/test_authorizer_rollback_contract.py::test_only_known_legacy_authorizer_expectation_is_adapted` → 合格 1 件
- `python -m pytest tests/architecture/core/test_authorizer_rollback_contract.py::test_unknown_authorizer_contract_is_not_accepted` → 合格 1 件
- `python -m pytest tests/architecture/core/test_recovery_contracts.py::test_interleaving_evidence` → 合格 1 件
- `python -m pytest tests/architecture/core/test_recovery_contracts.py::test_previous_deployment` → 合格 1 件
- `python -m pytest tests/architecture/core/test_recovery_contracts.py::test_release_evidence` → 合格 1 件

## DEV-130　障害操作列の証跡では成功したケースを重複なくそろえる

- `python -m pytest tests/architecture/core/test_recovery_contracts.py::test_recovery_report_rejects_incomplete_results` → 合格 1 件

## DEV-131　機能を追加するPRには新しい要件を登録する

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_feature_signals_require_new_item` → 合格 1 件

## DEV-132　要件を変更したPRに日付と今回の変更理由を追記する

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_changed_item_requires_new_reason` → 合格 1 件

## DEV-133　実装だけを変更するPRに要件への影響がない理由を書く

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_runtime_change_declares_impact` → 合格 1 件

## DEV-134　PR本文の変更も要件差分を検査し同じ先端の受入証跡を作る

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_pull_request_checks_requirements_and_evidence` → 合格 1 件
- `python -m pytest tests/architecture/core/test_requirement_retirement.py::test_stable_requirement_ids_reject_unreported_retirement` → 合格 4 件
- `python -m pytest tests/architecture/core/test_requirement_retirement.py::test_requirement_retirement_requires_exact_explicit_scope` → 合格 2 件
- `python -m pytest tests/architecture/core/test_requirement_retirement.py::test_requirement_retirement_does_not_reopen_prior_decisions` → 合格 1 件
- `python -m pytest tests/architecture/core/test_requirement_retirement.py::test_requirements_do_not_treat_a_parallel_addition_as_retired` → 合格 1 件

## DEV-135　DB移行や配備設定だけのPRにも要件への影響がない理由を書く

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_data_and_deployment_change_declares_impact` → 合格 3 件

## DEV-136　各テーブルのモデルを同名ファイルに置き共通のメタデータへ登録する

- `python -m pytest tests/architecture/database/test_persistence.py::test_model_files_match_registered_tables` → 合格 1 件

## DEV-137　監査履歴のリクエストID検索に索引を使い全件走査を許さない

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_query_plan_regressions` → 合格 1 件

## DEV-138　DB定義・履歴検索・測定コードの変更時に大量データ試験を必須実行して結果を保存する

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_database_scale_gate` → 合格 1 件
- `python -m pytest tests/architecture/database/test_table_contracts.py::test_database_scale_default_reaches_both_stages` → 合格 1 件

## DEV-139　大量履歴の絞り込みでは検索条件に効く索引を使い応答時間の上限を守る

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_database_scale_regressions` → 合格 1 件
- `python -m pytest tests/architecture/database/test_table_contracts.py::test_database_scale_uses_nearest_rank_p95` → 合格 1 件
- `python -m pytest tests/architecture/database/test_table_contracts.py::test_database_scale_uses_full_history_maximum` → 合格 1 件

## DEV-140　URLによる画面の振り分けを共通レイアウトに置かない

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_shared_layout_delegates_route_dispatch` → 合格 1 件

## DEV-141　画面ごとのAPI取得は機能側で行い共通ナビゲーションに置かない

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_page_loading_stays_in_the_feature` → 合格 1 件

## DEV-142　画面の定義と部品の描画・通信の責務を分ける

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_components_cannot_import_pages_and_pages_cannot_define_widgets` → 合格 1 件

## DEV-143　フロントエンドのファイルや公開処理の責務を日本語で示す

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_frontend_source_describes_files_and_public_functions` → 合格 1 件

## DEV-144　スタイルとマークアップの先頭に形式に合う日本語コメントを書く

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_markup_and_styles_require_a_japanese_comment` → 合格 1 件

## DEV-145　全画面の巡回で折りたたみの展開前後に操作と表の余白を実測する

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_all_screen_layouts_measure_spacing_before_and_after_expansion` → 合格 1 件

## DEV-146　全タスクカードは表示位置を覚える共通の詳細操作を使う

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_task_cards_use_shared_history_action` → 合格 1 件

## DEV-147　共通の一覧表とスクロール表の上下に8px以上の余白を設ける

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_table_containers_provide_shared_block_spacing` → 合格 1 件

## DEV-148　ガイドで引用する画面名は対応する実装または同じ手順の画面に合わせる

- `python -m pytest tests/architecture/frontend/test_guide_wording.py::test_all_guide_references_match_their_screens` → 合格 1 件

## DEV-149　審査理由と保存結果を場面ごとに書き画面表示と検索の時刻基準を区別する

- `python -m pytest tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis` → 合格 1 件

## DEV-150　商品を保存する画面はAPIの必須項目を入力または既定値で満たす

- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_listing_required_fields_match_save_contract` → 合格 1 件

## DEV-151　登録・編集・所属・プロフィールの画面と包括ルートに実画面の照合ケースを置く

- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_edit_routes_have_rendered_cases` → 合格 1 件

## DEV-152　CDKコンポーネントから組み立て元のスタックを参照しない

- `python -m pytest tests/architecture/infra/test_stack.py::test_components_do_not_import_the_stack` → 合格 1 件

## DEV-153　CDKの回帰テストで全リソースの用途説明を必須にする

- `python -m pytest tests/architecture/infra/test_stack.py::test_cdk_description_assertion_is_present` → 合格 1 件

## DEV-154　配備するアプリケーションLambdaの入口に共通のログコンテキストを設定する

- `python -m pytest tests/architecture/infra/test_stack.py::test_lambda_handlers_use_trace_context` → 合格 1 件

## DEV-155　配布するPythonのログ出力は共通のログ経路に限る

- `python -m pytest tests/architecture/logging/test_contract.py::test_application_logs_use_contract` → 合格 1 件

## DEV-156　掲載するログ定義書を型の項目と説明と列挙値に一致させる

- `python -m pytest tests/architecture/logging/test_contract.py::test_log_document_matches_contract` → 合格 1 件

## DEV-157　推論ワーカーの配布物だけで業務パッケージなしにハンドラーを起動準備できるようにする

- `python -m pytest tests/architecture/model/test_workers.py::test_packaged_worker_imports_independently` → 合格 2 件

## DEV-158　サンプルAPIの商品ごとにルートと入出力モデルと公開OpenAPIを一対一でそろえる

- `python -m pytest tests/architecture/sample_api/test_products.py::test_each_product_has_a_published_contract` → 合格 1 件

## DEV-159　スキーマ項目の日本語名をその宣言に付いた専用コメントから取る

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_schema_field_uses_only_the_comment_on_its_declaration` → 合格 1 件

## DEV-160　掲載する設計書のファイル名と内容をクリーンな再生成結果と一致させる

- `python -m pytest tests/architecture/tools/test_generated_files.py::test_published_design_matches_clean_generation` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_generated_files.py::test_generation_rejects_extra_missing_and_edited_files` → 合格 1 件

## DEV-161　実行したアサーションのないケースは未完了とし要件別証跡には実行した検査式だけを載せる

- `python -m pytest tests/architecture/tools/test_item_evidence.py::test_item_requires_observed_evidence` → 合格 1 件

## DEV-162　差分選択外でも実装再生で到達した検査式を要件別ページに載せる

- `python -m pytest tests/architecture/tools/test_item_evidence.py::test_replay_result_on_requirement_page` → 合格 1 件

## DEV-163　追加するアーキテクチャテストを開発ルールの完了条件に登録する

- `python -m pytest packages/tools/tests/test_dev_rules.py::test_architecture_checks_have_development_rules` → 合格 1 件

## DEV-164　配布するPythonモジュールのコードを850行以内に収める

- `python -m pytest tests/architecture/core/test_development_policy.py::test_runtime_file_size` → 合格 1 件

## DEV-165　チャット回答が待機期限に達したら待機を終えて再試行を案内する

- `python -m pytest packages/frontend/tests/test_required_guide_home.py::test_chat_pending_too_long_returns_a_retry_message` → 合格 1 件

## DEV-166　全パッケージで分岐を計測しカバレッジの下限を85％以上に保つ

- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_branch_floor` → 合格 1 件

## DEV-167　ワークスペースの既定のパッケージ取得先をPyPIに固定する

- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_package_index` → 合格 1 件

## DEV-168　モデル呼び出しの計算使用量を成功時も失敗時もGB秒で記録する

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_compute` → 合格 1 件

## DEV-169　運用ログ一覧と生成元の変更ではCDK合成から再生成して掲載版と一致させる

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_log_inventory_freshness_runs_when_its_inputs_change` → 合格 1 件

## DEV-170　登録画面と変更前後を比較する試験の対象を一致させる

- `python -m pytest tests/architecture/frontend/test_ui_baseline_registry.py::test_registry_detects_route_changes` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_scene_coverage.py::test_scene_inventory` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_scene_coverage.py::test_scene_results_require_all_variants` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_scene_coverage.py::test_scene_baseline_rejects_stale_or_forbidden` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_scene_coverage.py::test_scene_baseline_checks_image_identity` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_scene_coverage.py::test_scene_captures_reject_invalid_runs` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_demo_target_remeasured_per_image` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_missing_target_never_reuses_previous_coordinates` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_demo_step_contract_has_no_free_text` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_parallel_demo_runs_are_isolated` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_demo_invalid_geometry_and_context` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_disabled_demo_ignores_source` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_demo_series_links_synthetic_request` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_demo_metadata.py::test_demo_series_refuses_mixed_cases` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_video_workflows_cover_current_guide_and_scenes` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_video_timeline_requires_every_frame_and_caption` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_evidence.py::test_video_rejects_failed_skipped_and_mixed_results` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_evidence.py::test_video_rejects_live_configuration_and_secrets` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_evidence.py::test_caption_controls_belong_to_the_current_shot` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_evidence.py::test_video_distribution_rejects_corrupt_and_extra_files` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_release.py::test_guide_preview_selection` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_video_release.py::test_guide_edition_roles_and_offsets` → 合格 1 件
- `python -m pytest tests/architecture/core/test_ci_scope.py::test_guide_preview_failure_blocks_the_aggregate_job` → 合格 1 件
