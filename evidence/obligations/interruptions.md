# 移行の中断と再開

版管理表を空のDBに作成する前後から、両方向の各文の前後までを別接続で検査する。
試験用DBの自動確定とDSQLの列・非同期索引を模擬した検査を区別する。DSQL実機での中断・復旧は未測定。
中断中は調査と同じ版への再開、または退避の復元だけを認める。先端版・列・有効な索引を確認するまで新アプリの配備と初期登録を進めない。既存クライアントの停止は保証しない。
取消で破棄できるのは使用前の空表・NULL・未使用の自動補填値に限る。使用後は新しい列も含め全行を保護し、別領域へ退避を復元して照合する。
JSONの preserved は保存列、change は停止時点の差分、expected・observed・reapplied はスキーマと全行の比較値。試験値は合成した3行で、利用者の値を記録しない。

専用の空のPostgreSQLへの接続先を TABLE_TEST_POSTGRES_URL に設定して実行する。

```sh
MIGRATION_TRACES=artifacts/formal/tables uv run --locked --all-packages pytest -q packages/database/tests/test_table_migrations.py::test_interrupted_revision_matrix
```

## sqlite

実装 `3e9a7ec16f4ed61e637545d2070ee7128081d2fc`　450か所で再開・再適用が一致。[各停止位置・手順・差分](interruptions-sqlite.json)

|版|新設と初期値|中断数|同時起動|利用後の別領域への復元|
|---|---|---:|---|---|
|001|access_rights 空表、assets 空表、audit_events 空表|16|版記録の重複を拒否|全列一致|
|002|assets.base_path NULL|8|版記録の更新件数が0のため中止|全列一致|
|003|alert_rules 空表、assets.removed_at NULL、invocation_logs 空表、notice_reads 空表、notices 空表、portal_members 空表|28|版記録の更新件数が0のため中止|全列一致|
|004|access_rights.applicant NULL、access_rights.decision_note NULL、access_rights.subject NULL、affiliations 空表、api_keys 空表、assets.policy NULL、directory_tree 空表、invocation_logs.key_id NULL、invocation_units 空表|40|版記録の更新件数が0のため中止|全列一致|
|005|api_keys.config NULL、api_keys.created 未設定時のみ移行時刻、api_keys.mode NULL、credential_leases 空表、credential_rules 空表|26|版記録の更新件数が0のため中止|全列一致|
|006|access_rights.stage NULL、access_rights.submission NULL、assets.offers NULL、assets.release_note NULL、spec_releases 空表|24|版記録の更新件数が0のため中止|全列一致|
|007|inquiries 空表|8|版記録の更新件数が0のため中止|全列一致|
|008|invocation_logs.diagnostics NULL|8|版記録の更新件数が0のため中止|全列一致|
|009|assets.suspended NULL|8|版記録の更新件数が0のため中止|全列一致|
|010|asset_routes 空表|8|版記録の更新件数が0のため中止|全列一致|
|011|portal_member_profiles 空表|8|版記録の更新件数が0のため中止|全列一致|
|012|audit_events.target_subject NULL|8|版記録の更新件数が0のため中止|全列一致|
|013|assets.publication_request NULL、assets.responsible NULL|12|版記録の更新件数が0のため中止|全列一致|
|014|assets.tags NULL|8|版記録の更新件数が0のため中止|全列一致|
|015|索引のみ|48|版記録の更新件数が0のため中止|全列一致|
|016|assets.auto_classified NULL|8|版記録の更新件数が0のため中止|全列一致|
|017|inquiries.awaiting_confirmation NULL|8|版記録の更新件数が0のため中止|全列一致|
|018|catalog_activity 空表|10|版記録の更新件数が0のため中止|全列一致|
|019|upstream_limits 空表|8|版記録の更新件数が0のため中止|全列一致|
|020|索引のみ|20|版記録の更新件数が0のため中止|全列一致|
|021|assets.retirements NULL、assets.version_root NULL|12|版記録の更新件数が0のため中止|全列一致|
|022|stop_reasons 空表|8|版記録の更新件数が0のため中止|全列一致|
|023|access_rights.approval_basis NULL、access_rights.approval_request_id NULL、access_rights.approval_revision NULL、invocation_logs.approval_basis NULL、invocation_logs.approval_request_id NULL、invocation_logs.spec_release_number NULL|28|版記録の更新件数が0のため中止|全列一致|
|024|invocation_logs.spec_api_version NULL|8|版記録の更新件数が0のため中止|全列一致|
|025|audit_events.review_applicant NULL、audit_events.review_next_stage NULL、audit_events.review_purpose NULL、audit_events.review_scope NULL|20|版記録の更新件数が0のため中止|全列一致|
|026|inquiries.title NULL|8|版記録の更新件数が0のため中止|全列一致|
|027|provider_inquiries 空表|16|版記録の更新件数が0のため中止|全列一致|
|028|scoped_operation_rules 空表|12|版記録の更新件数が0のため中止|全列一致|
|029|alert_rules.observation_generation NULL、alert_rules.trigger_request_id NULL、alert_rules.trigger_window NULL、invocation_logs.period_rejection_ref NULL|24|版記録の更新件数が0のため中止|全列一致|

## postgresql

実装 `3e9a7ec16f4ed61e637545d2070ee7128081d2fc`　450か所で再開・再適用が一致。[各停止位置・手順・差分](interruptions-postgresql.json)

|版|新設と初期値|中断数|同時起動|利用後の別領域への復元|
|---|---|---:|---|---|
|001|access_rights 空表、assets 空表、audit_events 空表|16|版記録の重複を拒否|全列一致|
|002|assets.base_path NULL|8|版記録の更新件数が0のため中止|全列一致|
|003|alert_rules 空表、assets.removed_at NULL、invocation_logs 空表、notice_reads 空表、notices 空表、portal_members 空表|28|版記録の更新件数が0のため中止|全列一致|
|004|access_rights.applicant NULL、access_rights.decision_note NULL、access_rights.subject NULL、affiliations 空表、api_keys 空表、assets.policy NULL、directory_tree 空表、invocation_logs.key_id NULL、invocation_units 空表|40|版記録の更新件数が0のため中止|全列一致|
|005|api_keys.config NULL、api_keys.created 未設定時のみ移行時刻、api_keys.mode NULL、credential_leases 空表、credential_rules 空表|26|版記録の更新件数が0のため中止|全列一致|
|006|access_rights.stage NULL、access_rights.submission NULL、assets.offers NULL、assets.release_note NULL、spec_releases 空表|24|版記録の更新件数が0のため中止|全列一致|
|007|inquiries 空表|8|版記録の更新件数が0のため中止|全列一致|
|008|invocation_logs.diagnostics NULL|8|版記録の更新件数が0のため中止|全列一致|
|009|assets.suspended NULL|8|版記録の更新件数が0のため中止|全列一致|
|010|asset_routes 空表|8|版記録の更新件数が0のため中止|全列一致|
|011|portal_member_profiles 空表|8|版記録の更新件数が0のため中止|全列一致|
|012|audit_events.target_subject NULL|8|版記録の更新件数が0のため中止|全列一致|
|013|assets.publication_request NULL、assets.responsible NULL|12|版記録の更新件数が0のため中止|全列一致|
|014|assets.tags NULL|8|版記録の更新件数が0のため中止|全列一致|
|015|索引のみ|48|版記録の更新件数が0のため中止|全列一致|
|016|assets.auto_classified NULL|8|版記録の更新件数が0のため中止|全列一致|
|017|inquiries.awaiting_confirmation NULL|8|版記録の更新件数が0のため中止|全列一致|
|018|catalog_activity 空表|10|版記録の更新件数が0のため中止|全列一致|
|019|upstream_limits 空表|8|版記録の更新件数が0のため中止|全列一致|
|020|索引のみ|20|版記録の更新件数が0のため中止|全列一致|
|021|assets.retirements NULL、assets.version_root NULL|12|版記録の更新件数が0のため中止|全列一致|
|022|stop_reasons 空表|8|版記録の更新件数が0のため中止|全列一致|
|023|access_rights.approval_basis NULL、access_rights.approval_request_id NULL、access_rights.approval_revision NULL、invocation_logs.approval_basis NULL、invocation_logs.approval_request_id NULL、invocation_logs.spec_release_number NULL|28|版記録の更新件数が0のため中止|全列一致|
|024|invocation_logs.spec_api_version NULL|8|版記録の更新件数が0のため中止|全列一致|
|025|audit_events.review_applicant NULL、audit_events.review_next_stage NULL、audit_events.review_purpose NULL、audit_events.review_scope NULL|20|版記録の更新件数が0のため中止|全列一致|
|026|inquiries.title NULL|8|版記録の更新件数が0のため中止|全列一致|
|027|provider_inquiries 空表|16|版記録の更新件数が0のため中止|全列一致|
|028|scoped_operation_rules 空表|12|版記録の更新件数が0のため中止|全列一致|
|029|alert_rules.observation_generation NULL、alert_rules.trigger_request_id NULL、alert_rules.trigger_window NULL、invocation_logs.period_rejection_ref NULL|24|版記録の更新件数が0のため中止|全列一致|

