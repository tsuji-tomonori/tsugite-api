# 開発要件の判定結果

検証コミット　`588726d6bd7f89cc6c5cae201d0216aab8b714bd`

各件数は今回実行したpytestのケース数です。

## DEV-001　ポータルのルートが業務状態を直接書き換えず、状態遷移をドメイン層に委譲する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_route_policy_declarations` → 合格 1 件

## DEV-002　画面からDBドライバー・ORM・永続化層をインポートしない。

- `python -m pytest tests/architecture/core/test_dependencies.py::test_runtime_dependencies_respect_layer_boundaries` → 合格 1 件

## DEV-003　配布コードから他のモジュールの非公開名を直接インポートしない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_private_imports` → 合格 1 件

## DEV-004　画面とポータルAPIの機能間依存を検査し、循環があれば経路を報告する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_domain_import_graph` → 合格 1 件

## DEV-005　全実装のインポートを調べ、配布単位を越える未許可の依存を検出する。

- `python -m pytest tests/architecture/core/test_dependencies.py::test_runtime_dependencies_respect_layer_boundaries` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_boundary_checker_rejects_cross_layer_imports` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_boundary_checker_accepts_supported_collaboration` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_new_package_requires_layer_rules` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_relative_imports_resolve_with_original_line_numbers` → 合格 1 件

## DEV-006　ポータルのルートからAWS SDKクライアントを直接生成せず、共通設定を使う。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_routes_use_sdk_factory` → 合格 1 件

## DEV-007　配布関数の分岐数を65以下に収める。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_runtime_complexity` → 合格 1 件

## DEV-008　CDKで永続ステートマシンを追加する場合、物理名にバージョンを指定する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_workflow_version` → 適用対象なし（検査対象 0 件）
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_rules_with_no_current_targets_detect_violations` → 合格 1 件

## DEV-009　ポータルの一覧取得中に行ごとのDB照会を行わない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_loop_queries` → 合格 1 件
- `python -m pytest packages/backend/tests/test_catalog_tags.py::test_catalog_page_transfer` → 合格 1 件

## DEV-010　本番に配布するSQLのSELECT句で全列をワイルドカード指定しない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_sql_projection` → 合格 1 件

## DEV-011　カタログと外部利用者名簿をページ単位で取得できる。

- `python -m pytest packages/backend/tests/test_catalog_tags.py::test_catalog_page_transfer` → 合格 1 件
- `python -m pytest packages/backend/tests/test_required_member_directory.py::test_external_directory_pagination` → 合格 1 件

## DEV-012　公開処理の途中で失敗した場合は変更を取り消し、同じ要求を再試行できる。

- `python -m pytest packages/backend/tests/test_product_offers.py::test_publication_transaction_can_retry_after_failure` → 合格 3 件

## DEV-013　公開スクリプトのPromise一括実行を最大16件に制限する。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_bounded_promises` → 合格 1 件

## DEV-014　Pythonの外部HTTPクライアント生成と単発リクエストに明示的なタイムアウトを指定する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_transport_timeout` → 合格 1 件

## DEV-015　HTTPハンドラー内で同期的なファイル読み書きを行わない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_handler_file_io` → 合格 1 件

## DEV-016　保護する操作を認可方針に結び付け、専用の認証経路でも権限を検査する。

- `python -m pytest packages/backend/tests/test_cedar_authorization.py::test_unbound_operation_fails_at_startup` → 合格 1 件
- `python -m pytest packages/backend/tests/test_cedar_authorization.py::test_routes_outside_cedar_have_dedicated_boundaries` → 合格 1 件

## DEV-017　ポータルのJSONリクエストボディに型を明記したOpenAPIスキーマがある。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_body_schema` → 合格 1 件

## DEV-018　認証情報や機微なパラメーターをアプリケーションログに出力しない。

- `python -m pytest packages/logging/tests/test_logging.py::test_identity_and_parameter_privacy` → 合格 1 件
- `python -m pytest tests/architecture/backend/test_session_logs.py::test_parameters_have_logging_policy` → 合格 1 件
- `python -m pytest tests/architecture/logging/test_contract.py::test_output_aliases_are_checked` → 合格 1 件

## DEV-019　SQLの値はバインドし、動的に構成したSQL文字列を実行しない。

- `python -m pytest tests/architecture/database/test_sql_injection.py::test_sql_strings_are_parameterized` → 合格 1 件
- `python -m pytest tests/architecture/database/test_sql_injection.py::test_raw_sql_uses_fixed_templates` → 合格 1 件

## DEV-020　配布対象のソースにGitの秘密検査で禁止した認証情報を含めない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_secrets_in_runtime` → 合格 1 件

## DEV-021　HTTPルートの設定取得は設定モジュールを経由する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_route_environment` → 合格 1 件

## DEV-022　画面にはHTML文字列を直接挿入せず、安全なDOM操作を使う。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_html_insertion` → 合格 1 件

## DEV-023　Pythonとブラウザーで文字列をコードとして評価しない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_no_python_eval` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_javascript_evaluation` → 合格 1 件

## DEV-024　配布するPythonコードに空の例外処理を残さない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_empty_exception_handlers` → 合格 1 件

## DEV-025　公開スクリプトで生成したPromiseを未処理の式として破棄しない。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_handled_promises` → 合格 1 件

## DEV-026　決済SDKで支払いを作成する場合は同じ操作の再送に使う冪等キーを渡す。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_payment_idempotency` → 適用対象なし（検査対象 0 件）
- `python -m pytest packages/tools/tests/test_dev_rules.py::test_rules_with_no_current_targets_detect_violations` → 合格 1 件

## DEV-027　提供元APIとモデルワーカー用LambdaのAWS接続には明示的な再試行回数を設定する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_external_retry_policy` → 合格 1 件

## DEV-028　原因を記録せず広い例外を空の戻り値に変換しない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_broad_error_fallback` → 合格 1 件

## DEV-029　再実行される関数で登録する文書・ウィンドウのリスナーには解除条件を設ける。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_listener_lifetime` → 合格 1 件

## DEV-030　ワーカーの起動に失敗したときは失敗結果を保存し、受付側へ起動例外を返す。

- `python -m pytest packages/backend/tests/test_chat_jobs.py::test_worker_dispatch_failure_persists_retry_result` → 合格 1 件

## DEV-031　ブラウザー・API・モデルが同じ重要度、操作指示、安全な画面名と識別子を使う。

- `python -m pytest packages/logging/tests/test_logging.py::test_shared_record_levels_and_identifiers` → 合格 1 件

## DEV-032　モデル呼び出しの失敗を元のAPI・画面・利用者に結び付け、質問本文を記録しない。

- `python -m pytest packages/backend/tests/test_request_logs.py::test_model_worker_error_has_request_context` → 合格 1 件

## DEV-033　画面コードのCSSクラスにTailwindの任意値ユーティリティを埋め込まない。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_no_arbitrary_utilities` → 合格 1 件

## DEV-034　画面固有のCSSで配色・余白・文字サイズを指定するときは共通トークンを使う。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_feature_design_tokens` → 合格 1 件

## DEV-035　画面では操作の意図を指定した共有ボタンを使う。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_feature_buttons` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_portal_buttons_declare_their_intent` → 合格 1 件

## DEV-036　ポータルの重なり順は共通トークンで指定する。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_stacking_tokens` → 合格 1 件

## DEV-037　共通の操作ボタンに空の表示名を指定しない。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_button_labels` → 合格 1 件

## DEV-038　画面のHTMLとPythonテンプレート内に同じSVGパスを重複して埋め込まない。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_unique_inline_icons` → 合格 1 件

## DEV-039　ダッシュボードでは読込失敗と空の一覧を区別して表示する。

- `python -m pytest packages/frontend/tests/test_required_monitoring.py::test_dashboard_retry_distinguishes_unavailable_summary_from_empty_personal_logs` → 合格 1 件

## DEV-040　厳格型検査対象のDBモデルで明示的なAnyと強制キャストを使用しない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_strict_boundary_types` → 合格 1 件

## DEV-041　ブラウザースクリプトでts-ignoreによる型エラーの抑止を使用しない。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_type_suppression` → 合格 1 件

## DEV-042　個別のlint抑止には対象コードと理由を記載する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_lint_suppression_reason` → 合格 1 件

## DEV-043　pytestでテストをスキップする場合は理由に追跡Issue番号を記載する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_skip_issue` → 合格 1 件

## DEV-044　配布する具象関数には未実装を示す例外を残さない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_placeholder` → 合格 1 件

## DEV-045　本番の配布モジュールからテスト用モックライブラリを参照しない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_test_doubles` → 合格 1 件

## DEV-046　配布コードでは廃止対象の標準ライブラリAPIを使用しない。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_deprecated_calls` → 合格 1 件

## DEV-047　公開スクリプトが機能をエクスポートするときは名前を付ける。

- `python -m pytest tests/architecture/frontend/test_development_rules.py::test_named_exports` → 合格 1 件

## DEV-048　チャット受付・応答・照会・保存キーで同じ専用のジョブ識別子型を使用する。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_chat_identifier_boundary` → 合格 1 件

## DEV-049　Gitに登録する通常ファイルの配置と拡張子を照合し、配布先へのテストや作業用資材の混入を検出する。

- `python -m pytest tests/architecture/core/test_layout.py::test_repository_file_layout` → 合格 1 件
- `python -m pytest tests/architecture/core/test_layout.py::test_layout_rejects_misplaced_files` → 合格 1 件

## DEV-050　モデルの配布単位内に、埋め込み・文章生成・取得処理の各モジュールを実行する単体テストを置く。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_logic_has_package_tests` → 合格 1 件

## DEV-051　配布コードの名前付き処理はlambdaの代入を避けて関数宣言で定義する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_named_python_functions` → 合格 1 件

## DEV-052　モデルパッケージ以外の配布コードから推論SDKを直接インポートしない。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_gateway` → 合格 1 件

## DEV-053　検索計画と回答生成にJSON Schemaを指定する。

- `python -m pytest packages/model/tests/test_required_model.py::test_generation_workers_request_reproducible_schema_constrained_output` → 合格 2 件

## DEV-054　検索計画と回答生成で質問ごとの出力トークン予算を共有し、使い切ったら生成を停止する。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_agent_generation_budget` → 合格 1 件

## DEV-055　検索エージェントの関数呼び出しグラフに再帰を許さない。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_agent_call_graph` → 合格 1 件

## DEV-056　検索エージェントに渡した操作候補に破壊的な操作が含まれても実行しない。

- `python -m pytest packages/model/tests/test_required_model.py::test_no_permitted_search_target_skips_inference` → 合格 1 件

## DEV-057　生成に使ったシステム指示を役割と内容に対応する版で識別する。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_prompt_version` → 合格 1 件

## DEV-058　配布コードではmanifestのモデルリポジトリ名を直接指定しない。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_registry` → 合格 1 件

## DEV-059　モデル呼び出しの処理時間を成否にかかわらずミリ秒で記録する。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_latency` → 合格 1 件

## DEV-060　プロジェクトで設定されたリンターが成功する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_lint` → 合格 1 件

## DEV-061　プロジェクトで設定されたフォーマッターの検査が成功する。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_format` → 合格 1 件

## DEV-062　各方針から実在する受入テストや再生ケースを参照し、モデルの全ケースを使用する。

- `python -m pytest tests/architecture/core/test_formal_contracts.py::test_formal_requirement_coverage` → 合格 1 件

## DEV-063　無関係なモデル、生成JSONの編集、表示段落の例外では業務ルールの変更を通さない。

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_business_policy_requires_its_quint_domain` → 合格 1 件

## DEV-064　表示段落には理由と実装テストを求め、開発工程の指定は開発者の方針に限る。

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_implementation_only_policy_requires_category_reason_and_test` → 合格 1 件

## DEV-065　要件を変えずに参照モデルを変えると失敗し、別の要件への履歴追記では解除されない。

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_model_change_requires_referencing_history` → 合格 1 件

## DEV-066　同じモデルの別方針を更新しても、削除した方針のケースに差分が必要になる。

- `python -m pytest packages/tools/tests/test_formal_changes.py::test_removed_clause_requires_its_own_case_in_the_same_domain` → 合格 1 件

## DEV-067　操作列の途中打切りと無関係な項目だけの読取りを拒否し、全状態差分の観測を受理する。

- `python -m pytest packages/tools/tests/test_formal_trace_contract.py::test_formal_trace_requires_each_changed_step_to_be_observed` → 合格 1 件

## DEV-068　形式ケースに対応するテストを一件削除しても合格にしない。

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_deleted_test` → 合格 1 件

## DEV-069　実行アサーションを削除した再生証跡を合格にしない。

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_assertion_removal` → 合格 1 件

## DEV-070　操作直後の観測を一件削除した再生証跡を合格にしない。

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_observation_removal` → 合格 1 件

## DEV-071　完走数を短くした操作列を合格にしない。

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_truncated_trace` → 合格 1 件

## DEV-072　以前の実装コミットで作った証跡を再利用できない。

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_stale_commit` → 合格 1 件

## DEV-073　有限モデルの証明ログを一件省略しても合格にしない。

- `python -m pytest packages/tools/tests/test_formal_verification.py::test_replay_rejects_omitted_proof` → 合格 1 件

## DEV-074　全ケースのID・操作列・期待値・seed・モデルSHAをPythonから同じ順序で生成する。

- `python -m pytest packages/tools/tests/test_formal_case_generation.py::test_python_case_generation_is_deterministic_and_direct` → 合格 1 件

## DEV-075　全物理表・SQL更新経路・非OpenAPIを含む実登録操作を漏れなく分類して証跡を作る。

- `python -m pytest tests/architecture/database/test_refinement_evidence.py::test_all_tables_writes_and_routes_have_refinement_obligations` → 合格 1 件

## DEV-076　制約・遷移・移行・拒否・部分確定の欠陥を、対象テストを実行する変異として保持する。

- `python -m pytest tests/architecture/database/test_refinement_evidence.py::test_required_refinement_mutations_are_executed_by_the_required_gate` → 合格 1 件

## DEV-077　公開するOpenAPIをJSONで読み直し、再生成した全ポリシーと配備原本をバイト単位で照合する。

- `python -m pytest tests/architecture/tools/test_generated_files.py::test_generated_cedar_matches_openapi` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_generated_files.py::test_cedar_generation_reads_conditions_and_rejects_unknown_attributes` → 合格 1 件

## DEV-078　全保証を層間義務へ接続し、有限検査と実装適合性の範囲を生成する。

- `python -m pytest packages/tools/tests/test_cross_layer_refinement.py::test_cross_layer_guarantees_connect_models_and_implementation` → 合格 1 件

## DEV-079　業務テーブルと移行版管理テーブルに同名のQuint仕様が一つずつある。

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_each_physical_table_has_one_model` → 合格 1 件

## DEV-080　登録済みの全表で主キーと繰り返し列を調べ、所属・既読・集計・公開版の業務キーを照合する。

- `python -m pytest tests/architecture/database/test_relational_design.py::test_tables_preserve_relational_keys` → 合格 1 件
- `python -m pytest tests/architecture/database/test_relational_design.py::test_relational_rules_detect_redundancy` → 合格 1 件

## DEV-081　全表のモデル検査、移行の往復とCRUD観測の失敗が変更提案の合否に伝わる。

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_table_verification_blocks_merge` → 合格 1 件

## DEV-082　本文編集、定期検証、デプロイで対応するコミットの検査と証跡を必要とする。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_release_policy_workflows` → 合格 1 件

## DEV-083　Pythonの実装と型定義の冒頭に、役割を示す日本語のモジュール説明が一つだけある。

- `python -m pytest tests/architecture/core/test_packages.py::test_python_files_start_with_japanese_purpose` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_module_purpose_requires_one_japanese_docstring` → 合格 1 件

## DEV-084　どの単体テストでも定数だけのassertや同一式同士の等価比較を検出する。

- `python -m pytest tests/architecture/core/test_packages.py::test_unit_assertions_check_observations` → 合格 1 件

## DEV-085　全パッケージの行カバレッジの下限を90%以上に設定する。

- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_coverage_floor` → 合格 1 件

## DEV-086　Git追跡下の全非Python資材を入口と参照からたどり、孤立物とモデル中間物を拒否する。

- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_all_non_python_files_have_consumers` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_unreferenced_and_cyclic_resources_are_rejected` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_model_intermediates_are_rejected_and_tool_inputs_remain` → 合格 1 件

## DEV-087　登録された再利用ワークフロー・アクションとサンプルが、実行入口から参照されることを確かめる。

- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_local_actions_and_samples_have_consumers` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_reusable_workflows_require_reachable_callers` → 合格 1 件
- `python -m pytest tests/architecture/core/test_asset_reachability.py::test_sample_references_require_real_input_operations` → 合格 1 件

## DEV-088　全層の単体テスト・アーキテクチャテスト・E2Eに簡潔な日本語の説明がある。

- `python -m pytest tests/architecture/core/test_case_descriptions.py::test_test_cases_have_japanese_descriptions` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_case_discovery_includes_async_class_methods` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_case_explanation_requires_one_japanese_sentence` → 合格 1 件

## DEV-089　起動タスクや配備環境の入力を変更すると、掲載版の再生成が必要になる。

- `python -m pytest tests/architecture/core/test_document_sources.py::test_published_entrypoints_match_sources` → 合格 1 件

## DEV-090　要件原本と執筆用の指示を除き、公開文書には生成元と索引が必要である。

- `python -m pytest tests/architecture/core/test_document_sources.py::test_documents_have_sources` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_project_discovery_includes_new_components` → 合格 1 件

## DEV-091　設計解析とその補助モジュールで外部辞書の読み込みと正規表現を検出する。

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_design_analysis_uses_only_python_sources_and_syntax_trees` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_design_sources.py::test_analysis_policy_follows_renamed_helpers_and_relative_imports` → 合格 1 件

## DEV-092　コードやスタイルシートを読む開発ツールで正規表現による解析を検出する。

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_project_tools_do_not_parse_source_files_with_regex` → 合格 1 件

## DEV-093　廃止した用語集の復活と設計書生成パッケージへの外部辞書の追加を検出する。

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_design_source_directories_contain_no_sidecar_data` → 合格 1 件

## DEV-094　全API項目とDBカラムに業務用の和名がある。

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_business_names_cover_every_operation_field_and_database_column` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_design_sources.py::test_non_python_source_cannot_supply_business_names` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_design_sources.py::test_editing_declaration_comments_changes_openapi_and_design_pages` → 合格 1 件

## DEV-095　実装の関数・クラスは共通英語名を使い、テストと型定義を含む全宣言が命名規則に従う。

- `python -m pytest tests/architecture/core/test_identifiers.py::test_python_identifiers_follow_vocabulary` → 合格 1 件
- `python -m pytest tests/architecture/core/test_identifiers.py::test_identifier_rules_detect_nested_and_async_declarations` → 合格 1 件
- `python -m pytest tests/architecture/core/test_identifiers.py::test_javascript_identifier_rules_use_python_vocabulary` → 合格 1 件

## DEV-096　Verifyが一覧と操作列を再生成し、モデル検査・実装再生と証跡の保存を毎回実行する。

- `python -m pytest tests/architecture/core/test_formal_contracts.py::test_verify_runs_models_and_replays` → 合格 1 件

## DEV-097　記事や手順の追加、実操作テストの削除、手順番号の過不足を検出する。

- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_every_guide_step_has_an_operation_test` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_incomplete_guide_evidence_is_rejected` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_guide_coverage.py::test_feature_guides_cover_their_acceptance_cases` → 合格 1 件

## DEV-098　画面を横断して全入力と形式モデルを双方向に照合し、登録や必須判定の伝播漏れを検出する。

- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_inputs_have_model_cases` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_input_case_execution_is_required` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_skipped_editor_evidence_fails` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_input_model_rejects_bypasses` → 合格 1 件

## DEV-099　全パッケージがuvワークスペースに属し、単体テストと固有のアーキテクチャテストを持つ。

- `python -m pytest tests/architecture/core/test_packages.py::test_packages_have_collected_tests_and_metadata` → 合格 1 件

## DEV-100　共通ログのwheelがバックエンドを含む他の配布単位に依存せずに使える。

- `python -m pytest tests/architecture/logging/test_distribution.py::test_logging_library_is_standalone` → 合格 1 件

## DEV-101　エージェントが使う推論モデルの役割、取得元、ハッシュを検査する。

- `python -m pytest tests/architecture/model/test_distribution.py::test_model_distributes_pinned_weights` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_model_checker_rejects_unpinned_weight` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_model_distribution_requires_all_three_roles` → 合格 1 件

## DEV-102　DB層はHTTPのルーターに依存しない。

- `python -m pytest tests/architecture/database/test_persistence.py::test_persistence_has_no_http_dependencies` → 合格 1 件

## DEV-103　全画面で機能ごとの定義を検査し、共通コードへの画面登録と個別画面間の直接依存を検出する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_portal_screens_keep_their_feature_boundaries` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_feature_can_compose_components` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_feature_requires_local_screen_declaration` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_shared_code_cannot_own_or_import_an_individual_screen` → 合格 1 件
- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_feature_cannot_depend_on_another_screen_or_the_shell` → 合格 1 件

## DEV-104　起動画面が読む静的資材を照合し、参照のないファイルと参照先の欠落を検出する。

- `python -m pytest tests/architecture/frontend/test_public_assets.py::test_public_files_match_portal_references` → 合格 1 件

## DEV-105　登録した全検査の成功を必要とし、失敗・スキップ・未収集を証跡に区別して残す。

- `python -m pytest packages/tools/tests/test_dev_rules.py::test_development_rule_results` → 合格 1 件

## DEV-106　開発要件の重複した検査、欠番、壊れた参照を拒否し、実行結果の保存まで確認する。

- `python -m pytest packages/tools/tests/test_dev_rules.py::test_development_rule_registration` → 合格 1 件

## DEV-107　検索の判断処理を単独で配布し、ジョブの永続化をバックエンドに限定する。

- `python -m pytest tests/architecture/agent/test_distribution.py::test_agent_publishes_flat_worker_modules` → 合格 1 件

## DEV-108　CDKのAccess関数に指定したモジュールと関数が認証パッケージの配布対象にある。

- `python -m pytest tests/architecture/api-auth/test_entrypoint.py::test_authorizer_handler_belongs_to_api_auth` → 合格 1 件

## DEV-109　試行から到達するSQL・AWS操作を読み取りに制限し、実操作と同じ判定を必須にする。

- `python -m pytest tests/architecture/backend/test_preflight.py::test_previews_use_read_only_decisions` → 合格 1 件

## DEV-110　公開操作のOpenAPI IDと実装が対応する

- `python -m pytest tests/architecture/backend/test_routes.py::test_published_operations_have_stable_ids` → 合格 1 件

## DEV-111　FastAPIに登録した業務ルートはapis配下で定義し、下位層からルーターを参照しない。

- `python -m pytest tests/architecture/backend/test_routes.py::test_route_handlers_belong_to_api_layer` → 合格 1 件

## DEV-112　各パッケージの依存宣言から逆依存をたどり、変更元と利用側の単体テストを選ぶ。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_workspace_dependency_changes_verify_consumers` → 合格 1 件

## DEV-113　実装が他の配布単位から読み込むモジュールを解析し、変更時に利用側のテストが選ばれる。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_imported_modules_verify_their_actual_consumers` → 合格 1 件

## DEV-114　PR説明・CSS・各層のテスト変更で、キャッシュがなくても無関係な層やCDKを起動しない。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_verify_skips_unrelated_packages_even_without_coverage` → 合格 1 件

## DEV-115　AWSエミュレーターは合成済みテンプレートを使い、モデル定義の変更はCDKの単体テストでも検証する。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_emulator_and_model_manifest_verify_deployment_inputs` → 合格 1 件

## DEV-116　Verifyが差分判定の出力を使い、対象外のCDK合成・AWS・ブラウザー・単体テストを起動しない。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_workflow_runs_expensive_steps_only_for_selected_outputs` → 合格 1 件

## DEV-117　HTTP契約検査の失敗・中断・未実行では集約を失敗にし、すべて合格したときだけ成功する。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_http_contract_failure_blocks_the_aggregate_job` → 合格 1 件

## DEV-118　CIは単体テストの計測後にパッケージ別の行・分岐カバレッジを必須判定する。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_verify_enforces_package_unit_coverage` → 合格 1 件

## DEV-119　ブラウザー分割を同じ先端で実行し、全組の合算後に必須項目と要件別証跡を判定する。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_browser_shards_are_required_before_acceptance` → 合格 1 件

## DEV-120　コンパイルキャッシュの有無によらず合成・AWS検証を実行し、バックエンド単体を独立ジョブで一度だけ実行する。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_native_cache_and_backend_parallelism_keep_required_checks` → 合格 1 件

## DEV-121　エージェント・推論・画面・入力スキーマから責務外の通信や永続化に依存すると検出する。

- `python -m pytest tests/architecture/core/test_dependencies.py::test_io_adapters_stay_in_their_layer` → 合格 1 件

## DEV-122　執筆用のリンク・実行コマンドの参照先が存在し、要件のひな形を読み込める。

- `python -m pytest tests/architecture/core/test_document_sources.py::test_authoring_links_and_template` → 合格 1 件

## DEV-123　要件・設計書・生成文書・各層の説明書は、日本語を含む表題で目的を示す。

- `python -m pytest tests/architecture/core/test_documents.py::test_markdown_documents_have_japanese_titles` → 合格 1 件
- `python -m pytest tests/architecture/core/test_rule_checks.py::test_document_checker_uses_title_outside_code_examples` → 合格 1 件

## DEV-124　全要件の固定ID・要件文・必須の節・共通語彙を索引生成と同じ規則で検査する。

- `python -m pytest tests/architecture/core/test_documents.py::test_requirements_follow_the_project_vocabulary` → 合格 1 件

## DEV-125　入口のない相互再帰を検出し、コールバック・公開関数・登録済みの入口を保つ。

- `python -m pytest tests/architecture/core/test_python_usage.py::test_local_cycles_and_registered_functions` → 合格 1 件

## DEV-126　名前空間への動的アクセスとテスト専用の参照は要レビューにとどめる。

- `python -m pytest tests/architecture/core/test_python_usage.py::test_dynamic_and_test_only_findings` → 合格 1 件

## DEV-127　別モジュール間の孤立した循環を検出し、同名関数の別名利用を正しい所有元に結ぶ。

- `python -m pytest tests/architecture/core/test_python_usage.py::test_private_imports_respect_owner_and_reachability` → 合格 1 件

## DEV-128　Git差分から追加と最後の参照削除を検出し、既存警告の行移動を無視する。

- `python -m pytest tests/architecture/core/test_python_usage.py::test_git_diff_reports_only_newly_isolated_functions` → 合格 1 件

## DEV-129　各障害の操作列に実装テストがあり、全件の成功と不変条件の反例を必須CIで照合する。

- `python -m pytest tests/architecture/core/test_recovery_contracts.py::test_recovery_contracts` → 合格 1 件

## DEV-130　失敗・エラー・スキップ・未実行・重複したケースはいずれも成功として扱わない。

- `python -m pytest tests/architecture/core/test_recovery_contracts.py::test_recovery_report_rejects_incomplete_results` → 合格 1 件

## DEV-131　ブランチ、PR件名・本文、コミットのいずれかで示された機能追加には新規要件を求める。

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_feature_signals_require_new_item` → 合格 1 件

## DEV-132　既存の履歴の使い回しを拒否し、同じPRで追記した日付と理由だけを受け付ける。

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_changed_item_requires_new_reason` → 合格 1 件

## DEV-133　実装だけの差分ではテンプレート内のコメントを除き、要件が変わらない理由を求める。

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_runtime_change_declares_impact` → 合格 1 件

## DEV-134　PRの本文変更でも要件差分を検査し、同一コミットで受入テストの証跡を生成する。

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_pull_request_checks_requirements_and_evidence` → 合格 1 件

## DEV-135　DB移行や配備設定だけの差分でも要件が変わらない理由を求める。

- `python -m pytest tests/architecture/core/test_requirement_maintenance.py::test_data_and_deployment_change_declares_impact` → 合格 3 件

## DEV-136　各テーブルと同名のファイルにモデルを1件置き、全モデルを共通のメタデータに登録する。

- `python -m pytest tests/architecture/database/test_persistence.py::test_model_files_match_registered_tables` → 合格 1 件

## DEV-137　監査履歴の索引を外すと全件走査と索引の利用漏れを検出し、別の検索の許可では通過しない。

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_query_plan_regressions` → 合格 1 件

## DEV-138　DDLと測定コードの変更を判定し、大量データ検証を必須ジョブで実行して測定結果を保存する。

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_database_scale_gate` → 合格 1 件

## DEV-139　対象表の全件走査、検索と無関係な索引、P95の上限超過をそれぞれ検出する。

- `python -m pytest tests/architecture/database/test_table_contracts.py::test_database_scale_regressions` → 合格 1 件

## DEV-140　共通レイアウトへのURL別の条件分岐を検出し、通知やガイドへのリンクを許可する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_shared_layout_delegates_route_dispatch` → 合格 1 件

## DEV-141　遷移時の状態破棄を許可し、共通ナビゲーションに戻した画面別API取得を検出する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_page_loading_stays_in_the_feature` → 合格 1 件

## DEV-142　部品からの画面参照とページ内の独自描画を別名・相対インポートでも検出する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_components_cannot_import_pages_and_pages_cannot_define_widgets` → 合格 1 件

## DEV-143　フロントのソース先頭行と公開関数の説明が日本語で記述されていることを確認する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_frontend_source_describes_files_and_public_functions` → 合格 1 件

## DEV-144　スタイルとマークアップは、各形式のコメントで先頭に日本語の説明を書く。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_markup_and_styles_require_a_japanese_comment` → 合格 1 件

## DEV-145　全画面の巡回が、折りたたみの展開前後に操作と表の余白を実測することを保証する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_all_screen_layouts_measure_spacing_before_and_after_expansion` → 合格 1 件

## DEV-146　一覧にある全タスクカードが、表示位置を記憶する共通の詳細操作を経由する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_task_cards_use_shared_history_action` → 合格 1 件

## DEV-147　共通の一覧表とスクロール表の上下に、通常のスタイルで最低8pxを確保する。

- `python -m pytest tests/architecture/frontend/test_frontend_screens.py::test_table_containers_provide_shared_block_spacing` → 合格 1 件

## DEV-148　全記事の本文・結果・クイックスタートにある引用名を実装または実画面で照合する同じ手順の赤枠に限定する。

- `python -m pytest tests/architecture/frontend/test_guide_wording.py::test_all_guide_references_match_their_screens` → 合格 1 件

## DEV-149　同じ画面に存在する理由欄や保存メッセージを取り違えたり、一覧の時刻をUTCと説明したりすると失敗する。

- `python -m pytest tests/architecture/frontend/test_guide_wording.py::test_guide_explains_review_outcomes_and_time_basis` → 合格 1 件

## DEV-150　保存APIの必須項目が増えたときは自動補完・固定値・画面入力の対応を見直す。

- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_listing_required_fields_match_save_contract` → 合格 1 件

## DEV-151　編集・所属・プロフィールの登録ルートと包括ルートに実画面の照合ケースを必須とする。

- `python -m pytest tests/architecture/frontend/test_input_labels.py::test_edit_routes_have_rendered_cases` → 合格 1 件

## DEV-152　CDKスタックが各コンポーネントを組み立て、コンポーネントからスタックを参照しない。

- `python -m pytest tests/architecture/infra/test_stack.py::test_components_do_not_import_the_stack` → 合格 1 件

## DEV-153　CDKの回帰テストに全リソースの用途を検査するアサーションが存在する。

- `python -m pytest tests/architecture/infra/test_stack.py::test_cdk_description_assertion_is_present` → 合格 1 件

## DEV-154　合成した全アプリ関数の実際の入口に、共通のログコンテキストが設定されている。

- `python -m pytest tests/architecture/infra/test_stack.py::test_lambda_handlers_use_trace_context` → 合格 1 件

## DEV-155　全配布アプリで標準出力・ロガー・コンソールへの直接書き込みを検出する。

- `python -m pytest tests/architecture/logging/test_contract.py::test_application_logs_use_contract` → 合格 1 件

## DEV-156　項目・和名・説明・全列挙値を型から生成し、保存した定義書との差分を検出する。

- `python -m pytest tests/architecture/logging/test_contract.py::test_log_document_matches_contract` → 合格 1 件

## DEV-157　推論関数の配布物から業務パッケージを読み込まずにハンドラーを起動準備できる。

- `python -m pytest tests/architecture/model/test_workers.py::test_packaged_worker_imports_independently` → 合格 2 件

## DEV-158　商品ごとにルート、入出力モデル、公開用OpenAPIが一対一で対応する。

- `python -m pytest tests/architecture/sample_api/test_products.py::test_each_product_has_a_published_contract` → 合格 1 件

## DEV-159　同名項目の和名を各モデルから取得し、文字列中の偽コメントや通常の注釈を無視する。

- `python -m pytest tests/architecture/tools/test_design_sources.py::test_schema_field_uses_only_the_comment_on_its_declaration` → 合格 1 件

## DEV-160　空の出力先から再生成したファイル名と内容を比較し、掲載版の混入・欠落・手編集を検出する。

- `python -m pytest tests/architecture/tools/test_generated_files.py::test_published_design_matches_clean_generation` → 合格 1 件
- `python -m pytest tests/architecture/tools/test_generated_files.py::test_generation_rejects_extra_missing_and_edited_files` → 合格 1 件

## DEV-161　通信やログだけのケースを未完了とし、実行したアサーションだけをケースごとに掲載する。

- `python -m pytest tests/architecture/tools/test_item_evidence.py::test_item_requires_observed_evidence` → 合格 1 件

## DEV-162　差分対象外でも実装を再生したケースで到達した検査式を要件別ページで確認できる。

- `python -m pytest tests/architecture/tools/test_item_evidence.py::test_replay_result_on_requirement_page` → 合格 1 件

## DEV-163　アーキテクチャテストを追加したら、その検査に対応する完了条件を登録する。

- `python -m pytest packages/tools/tests/test_dev_rules.py::test_architecture_checks_have_development_rules` → 合格 1 件

## DEV-164　配布モジュールのコードを850行以内に収める。

- `python -m pytest tests/architecture/core/test_development_policy.py::test_runtime_file_size` → 合格 1 件

## DEV-165　チャットの読込待ちが制限時間を超えたら再試行を案内する。

- `python -m pytest packages/frontend/tests/test_required_guide_home.py::test_chat_pending_too_long_returns_a_retry_message` → 合格 1 件

## DEV-166　全パッケージで分岐を計測し、分岐カバレッジの下限を85%以上に設定する。

- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_branch_floor` → 合格 1 件

## DEV-167　ワークスペースが使う既定のパッケージ取得先をPyPIに固定する。

- `python -m pytest tests/architecture/core/test_packages.py::test_workspace_package_index` → 合格 1 件

## DEV-168　モデル呼び出しの計算使用量を成否にかかわらずGB秒で記録する。

- `python -m pytest tests/architecture/model/test_development_rules.py::test_model_compute` → 合格 1 件

## DEV-169　運用ログ一覧や生成元を変えたPRでは、CDK合成から一覧を再生成し、コミット済みの一覧と照合する。

- `python -m pytest tests/architecture/core/test_ci_scope.py::test_log_inventory_freshness_runs_when_its_inputs_change` → 合格 1 件
