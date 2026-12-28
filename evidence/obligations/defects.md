# 業務上の必須欠陥と検出した検査式

実装 `3e9a7ec16f4ed61e637545d2070ee7128081d2fc`　PR・定期とも必須全件、試験ごとに独立した合成SQLite　必須非等価 9/9 件検出。
同値・到達不能による除外、未判定、生存はいずれも0件。同値性の一般的な判定は扱わない。
検査式を除く対照試験は分母に含めない。SQLの値は保存せず、実行文と取引終了時点の書込列を比較する。
認可・再送の分岐はHTTP判定を観測する。DB制約と補填はSQLiteでの変異による確認に限る。

[実行文と件数、対象と検査式の全記録](defects.json)

```sh
uv run --locked --all-packages python -m tests.support.defect_evidence /tmp/defects.json
```

## 一覧で別人の申請を混入

変更元 `packages/backend/src/app/core/access_visibility.py`　正常版 `passed`　欠陥版 `detected`
- `packages/backend/tests/test_operation_effects.py::test_requests_match_visible_rows_and_columns`
- 379行目　`[request-visible-multiset] Counter((row['id'] for row in rows)) == expected`
- 受入テストの直接の観測先と検出力の検査　[REQ-074/AC-05/test_requests_match_visible_rows_and_columns](REQ-074.md)、[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)

```diff
- SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision, assets.id AS id_1, assets.owner, assets.name, assets.summary, assets.tags, assets.auto_classified, assets.base_path, assets.offers, assets.release_note, assets.publication_request, assets.responsible, assets.targets, assets.policy, assets.removed_at, assets.published, assets.suspended, assets.version_root, assets.retirements, assets.revision AS revision_1, (SELECT audit_events.detail FROM audit_events WHERE audit_events.asset_id = access_rights.asset_id AND audit_events.project = access_rights.project AND audit_events.environment = access_rights.environment AND audit_events.action IN (?, ?, ?, ?) ORDER BY audit_events.at DESC, audit_events.id DESC LIMIT ? OFFSET ?) AS anon_1, asset_routes_1.asset_id AS asset_id_1, asset_routes_1.slug FROM access_rights JOIN assets ON assets.id = access_rights.asset_id LEFT OUTER JOIN asset_routes AS asset_routes_1 ON assets.id = asset_routes_1.asset_id WHERE assets.removed_at IS NULL AND (access_rights.subject = ? OR access_rights.subject IS NULL AND access_rights.project IN (?)) ORDER BY assets.name, access_rights.project, access_rights.environment
+ SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision, assets.id AS id_1, assets.owner, assets.name, assets.summary, assets.tags, assets.auto_classified, assets.base_path, assets.offers, assets.release_note, assets.publication_request, assets.responsible, assets.targets, assets.policy, assets.removed_at, assets.published, assets.suspended, assets.version_root, assets.retirements, assets.revision AS revision_1, (SELECT audit_events.detail FROM audit_events WHERE audit_events.asset_id = access_rights.asset_id AND audit_events.project = access_rights.project AND audit_events.environment = access_rights.environment AND audit_events.action IN (?, ?, ?, ?) ORDER BY audit_events.at DESC, audit_events.id DESC LIMIT ? OFFSET ?) AS anon_1, asset_routes_1.asset_id AS asset_id_1, asset_routes_1.slug FROM access_rights JOIN assets ON assets.id = access_rights.asset_id LEFT OUTER JOIN asset_routes AS asset_routes_1 ON assets.id = asset_routes_1.asset_id WHERE assets.removed_at IS NULL AND (access_rights.subject = ? OR access_rights.project IN (?)) ORDER BY assets.name, access_rights.project, access_rights.environment
```

## 公開審査だけを公開版の保存前に部分確定する

変更元 `packages/backend/src/app/apis/provider/publish.py`　正常版 `passed`　欠陥版 `detected`
- `packages/backend/tests/test_product_offers.py::test_publication_transaction_can_retry_after_failure[release]`
- 216行目　`[publication-rollback] snapshot() == before`
- 受入テストの直接の観測先と検出力の検査　[REQ-042/AC-01/test_publication_transaction_can_retry_after_failure](REQ-042.md)、[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)

```diff
- ROLLBACK UPDATE assets SET | INSERT INTO audit_events | UPDATE assets SET | INSERT INTO spec_releases
+ COMMIT UPDATE assets SET | INSERT INTO audit_events
```

## 公開審査の試行を利用審査として評価する

変更元 `packages/backend/src/app/authorization/boundary.py`　正常版 `passed`　欠陥版 `detected`
- `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration[portalaccess.reviewTrialTest]`
- 207行目　`[review-trial] response.status_code == ((201 if action == 'register' else 200) if expected else 403)`
- 受入テストの直接の観測先と検出力の検査　[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)、[REQ-106/AC-03/portalaccess.reviewTrialTest](REQ-106.md)

## 利用申請と競合した商品更新の版条件を除去

変更元 `packages/backend/src/app/apis/discover/apply.py`　正常版 `passed`　欠陥版 `detected`
- `tests/architecture/database/test_defect_evidence.py::test_conflicting_product_edit`
- 38行目　`[offer-revision] response.status_code == 409`
- 受入テストの直接の観測先と検出力の検査　[REQ-074/AC-05/test_conflicting_product_edit](REQ-074.md)、[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)

```diff
- UPDATE assets SET published=assets.published WHERE assets.id = ? AND assets.revision = ? RETURNING id
+ UPDATE assets SET published=assets.published WHERE assets.id = ? RETURNING id
```

## 呼び出し名の一意制約を外す

変更元 `packages/database/migrations/versions/v010_asset_routes.py`　正常版 `passed`　欠陥版 `detected`
- `packages/database/tests/test_table_migrations.py::test_migrated_tables_match_quint[sqlite]`
- 139行目　`[migration-unique] table['unique'] == unique`
- 受入テストの直接の観測先と検出力の検査　[REQ-074/AC-02/test_migrated_tables_match_quint](REQ-074.md)、[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)

```diff
- CREATE TABLE IF NOT EXISTS asset_routes ( asset_id VARCHAR(?) NOT NULL, slug VARCHAR(?) NOT NULL, PRIMARY KEY (asset_id), UNIQUE (slug) )
+ CREATE TABLE IF NOT EXISTS asset_routes ( asset_id VARCHAR(?) NOT NULL, slug VARCHAR(?) NOT NULL, PRIMARY KEY (asset_id) )
```

## 商品と申請の結合条件を削除

変更元 `packages/backend/src/app/apis/tasks/requests.py`　正常版 `passed`　欠陥版 `detected`
- `packages/backend/tests/test_operation_effects.py::test_requests_match_visible_rows_and_columns`
- 379行目　`[request-visible-multiset] Counter((row['id'] for row in rows)) == expected`
- 受入テストの直接の観測先と検出力の検査　[REQ-074/AC-05/test_requests_match_visible_rows_and_columns](REQ-074.md)、[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)

```diff
- SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision, assets.id AS id_1, assets.owner, assets.name, assets.summary, assets.tags, assets.auto_classified, assets.base_path, assets.offers, assets.release_note, assets.publication_request, assets.responsible, assets.targets, assets.policy, assets.removed_at, assets.published, assets.suspended, assets.version_root, assets.retirements, assets.revision AS revision_1, (SELECT audit_events.detail FROM audit_events WHERE audit_events.asset_id = access_rights.asset_id AND audit_events.project = access_rights.project AND audit_events.environment = access_rights.environment AND audit_events.action IN (?, ?, ?, ?) ORDER BY audit_events.at DESC, audit_events.id DESC LIMIT ? OFFSET ?) AS anon_1, asset_routes_1.asset_id AS asset_id_1, asset_routes_1.slug FROM access_rights JOIN assets ON assets.id = access_rights.asset_id LEFT OUTER JOIN asset_routes AS asset_routes_1 ON assets.id = asset_routes_1.asset_id WHERE assets.removed_at IS NULL AND (access_rights.subject = ? OR access_rights.subject IS NULL AND access_rights.project IN (?)) ORDER BY assets.name, access_rights.project, access_rights.environment
+ SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision, assets.id AS id_1, assets.owner, assets.name, assets.summary, assets.tags, assets.auto_classified, assets.base_path, assets.offers, assets.release_note, assets.publication_request, assets.responsible, assets.targets, assets.policy, assets.removed_at, assets.published, assets.suspended, assets.version_root, assets.retirements, assets.revision AS revision_1, (SELECT audit_events.detail FROM audit_events WHERE audit_events.asset_id = access_rights.asset_id AND audit_events.project = access_rights.project AND audit_events.environment = access_rights.environment AND audit_events.action IN (?, ?, ?, ?) ORDER BY audit_events.at DESC, audit_events.id DESC LIMIT ? OFFSET ?) AS anon_1, asset_routes_1.asset_id AS asset_id_1, asset_routes_1.slug FROM access_rights JOIN assets ON assets.id = assets.id LEFT OUTER JOIN asset_routes AS asset_routes_1 ON assets.id = asset_routes_1.asset_id WHERE assets.removed_at IS NULL AND (access_rights.subject = ? OR access_rights.subject IS NULL AND access_rights.project IN (?)) ORDER BY assets.name, access_rights.project, access_rights.environment
```

## 既存の認証情報の発行時刻を移行時に補填しない

変更元 `packages/database/migrations/versions/v005_credentials.py`　正常版 `passed`　欠陥版 `detected`
- `packages/database/tests/test_table_migrations.py::test_each_revision_preserves_data_and_restores_schema[sqlite]`
- 225行目　`[migration-created] new[key] is not None`
- 受入テストの直接の観測先と検出力の検査　[REQ-074/AC-02/test_each_revision_preserves_data_and_restores_schema](REQ-074.md)、[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)

```diff
- UPDATE api_keys SET created = ? WHERE created IS NULL
+ UPDATE api_keys SET created = ? WHERE created IS NOT NULL
```

## 月次集計から環境を除去

変更元 `packages/backend/src/app/apis/organization/metrics.py`　正常版 `passed`　欠陥版 `detected`
- `packages/backend/tests/test_operation_effects.py::test_authorizer_and_department_snapshot`
- 322行目　`[monthly-environment] counts['calls'] == expected and (counts['p95_ms'] is not None) == bool(expected)`
- 受入テストの直接の観測先と検出力の検査　[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)、[REQ-091/AC-08/test_authorizer_and_department_snapshot](REQ-091.md)

同じ欠陥で検査式を除去　`survived`

```diff
- SELECT anon_1.duration_ms, anon_1.total FROM (SELECT anon_2.duration_ms AS duration_ms, sum(anon_2.n) OVER (ORDER BY anon_2.duration_ms) AS cumulative, sum(anon_2.n) OVER () AS total FROM (SELECT invocation_logs.duration_ms AS duration_ms, count(*) AS n FROM invocation_logs WHERE invocation_logs.at >= ? AND invocation_logs.at < ? AND invocation_logs.environment = ? AND invocation_logs.request_id IN (SELECT invocation_units.request_id FROM invocation_units WHERE invocation_units.unit_id = ?) GROUP BY invocation_logs.duration_ms) AS anon_2) AS anon_1 WHERE anon_1.cumulative * ? >= anon_1.total * ? ORDER BY anon_1.duration_ms LIMIT ? OFFSET ?
+ SELECT anon_1.duration_ms, anon_1.total FROM (SELECT anon_2.duration_ms AS duration_ms, sum(anon_2.n) OVER (ORDER BY anon_2.duration_ms) AS cumulative, sum(anon_2.n) OVER () AS total FROM (SELECT invocation_logs.duration_ms AS duration_ms, count(*) AS n FROM invocation_logs WHERE invocation_logs.at >= ? AND invocation_logs.at < ? AND invocation_logs.request_id IN (SELECT invocation_units.request_id FROM invocation_units WHERE invocation_units.unit_id = ?) GROUP BY invocation_logs.duration_ms) AS anon_2) AS anon_1 WHERE anon_1.cumulative * ? >= anon_1.total * ? ORDER BY anon_1.duration_ms LIMIT ? OFFSET ?
```

## 確定した問い合わせにも回答を書き込む

変更元 `packages/backend/src/app/apis/tasks/inquiries.py`　正常版 `passed`　欠陥版 `detected`
- `tests/recovery/test_inquiries.py::test_concurrent_replies[different]`
- 94行目　`[inquiry-retry] retry.status_code == trace[-1]['status']`
- 操作の実装から逆引きした影響先と検出力の検査　[REQ-016/AC-02/inquiries.inquiryTest](REQ-016.md)、[REQ-017/AC-01/inquiries.inquiryTest](REQ-017.md)、[REQ-017/AC-01/test_inquiry_requires_explicit_submission_and_private_reply](REQ-017.md)、[REQ-035/AC-01/inquiries.inquiryTest](REQ-035.md)、[REQ-035/AC-02/inquirytitle.optionalTitleTest](REQ-035.md)、[REQ-035/AC-02/test_inquiry_titles_and_admin_only_sender_names](REQ-035.md)、[REQ-067/AC-01/inquiries.inquiryTest](REQ-067.md)、[REQ-067/AC-01/test_inquiry_requires_explicit_submission_and_private_reply](REQ-067.md)、[REQ-067/AC-03/test_inquiry_titles_and_admin_only_sender_names](REQ-067.md)、[REQ-067/AC-04/test_provider_inquiry_sharing_assignment_and_revocation](REQ-067.md)、[REQ-074/AC-05/test_required_defect_evidence](REQ-074.md)、[REQ-094/AC-01/test_notification_task_board](REQ-094.md)、[REQ-094/AC-03/test_inquiry_badge_independent_of_read_state](REQ-094.md)、[REQ-094/AC-03/test_notification_task_board](REQ-094.md)、[REQ-094/AC-04/inquiries.retryTest](REQ-094.md)、[REQ-094/AC-06/inquiries.confirmationTest](REQ-094.md)、[REQ-094/AC-06/test_confirmation_pages](REQ-094.md)、[REQ-094/AC-06/test_notification_task_board](REQ-094.md)、[REQ-094/AC-09/test_notification_task_board](REQ-094.md)、[REQ-094/AC-09/test_shared_task_visibility](REQ-094.md)

