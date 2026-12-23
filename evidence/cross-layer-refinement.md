# 層間詳細化の検証結果

Python正本から生成した。有限状態の全称検査と実装試験を接続するが、Python実装そのものを一般定理として証明したとは主張しない。

## 判定

- 接続済み保証　9件
- 検証済み層間義務　6件（安全性4件、活性2件）
- 再生可能な反例　6件
- 一般化された定理証明　0件（未実施）
- 実装未証明部分　Python・SQL・HTTP実装は試験による適合性確認

## 層の保証

| 保証 | 層 | 主張 | 非空虚性の観測 |
| --- | --- | --- | --- |
| `AUTH-1` | 認証 | 呼出主体と資格の世代を確定する | 認証なし・旧資格を拒否する試験 |
| `DB-1` | 利用権DB | 商品・版・組織・環境ごとの有効な利用権だけを返す | 許可と取消後のDB状態 |
| `CEDAR-1` | Cedar | 独立Python規則と同じ入力だけを許可する | 32条件と1,152条件の全称照合 |
| `FLOW-1` | 承認 | 本人・早期合流・重複判断を拒否する | 192決定と同時判断の反例 |
| `FORWARD-1` | 転送 | 認証・利用権・Cedar許可後だけ上流を一度呼ぶ | HTTP応答と上流呼出回数 |
| `AUDIT-1` | 監査 | 確定した判断と転送結果を一度記録する | 監査行とトレースID |
| `VERSION-1` | 版管理 | 商品版と環境を越えて終了・通知しない | 版移行の操作列 |
| `RECOVERY-1` | 回復 | 競合・再試行・応答消失後も単一の確定結果へ戻る | 回復モデルと実装の故障順序 |
| `FAIR-1` | 実行環境 | 外部処理は有限回の一時失敗後に実行機会を得る | 回復試験の有限失敗境界 |

## 層間の証明義務

| 義務 | 種別 | 主張 | 仮定 | 形式ケース | 実装適合性 | 検出する変異 | 保証水準 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `XL-01` | 安全性 | 認証または利用権またはCedar判定が拒否した呼出しを上流へ転送しない | `AUTH-1`、`DB-1`、`CEDAR-1`、`FORWARD-1` | `invocationaccess.invocationTest`<br>`grants.scopeTest`<br>`grants.lifecycleTest` | `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`<br>`packages/backend/tests/test_catalog.py::test_lifecycle` | ポータルのログインだけで転送を許可する | 有限状態検査＋実装適合性試験 |
| `XL-02` | 活性 | 有効な利用権と許可判定があり上流が応答する呼出しを一度転送する | `AUTH-1`、`DB-1`、`CEDAR-1`、`FORWARD-1`、`FAIR-1` | `invocationaccess.invocationTest`<br>`grants.scopeTest` | `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration` | 必須変異：他環境の承認を利用条件へ混ぜる | 有限状態検査＋実装適合性試験 |
| `XL-03` | 安全性 | 申請本人、先行未完了、同じ版の二回目の最終判断を確定しない | `AUTH-1`、`FLOW-1`、`AUDIT-1`、`RECOVERY-1` | `approvalflow.joinTest`<br>`approvalflow.firstThenJoinTest` | `packages/backend/tests/test_quint_approval_flow.py::test_parallel_review_integration`<br>`tests/recovery/test_writes.py::test_review_race` | 必須変異：同じ版の二重判断を許す | 有限状態検査＋実装適合性試験 |
| `XL-04` | 安全性 | 別組織・別環境・別版の承認、終了、通知を対象の状態へ混ぜない | `DB-1`、`CEDAR-1`、`VERSION-1`、`AUDIT-1` | `grants.scopeTest`<br>`versionmigration.migrateTest` | `packages/tools/tests/test_requirement_formalization.py::test_invocation_reference_rule_covers_boundaries_and_isolates_environments`<br>`packages/backend/tests/test_quint_versions.py::test_version_migration_preserves_isolation` | 別環境の終了日時で旧版を止める | 有限状態検査＋実装適合性試験 |
| `XL-05` | 活性 | 版移行の対象者への通知生成と、有限回の一時失敗後に再試行すれば配信へ到達する | `VERSION-1`、`RECOVERY-1`、`FAIR-1` | `versionmigration.migrateTest` | `packages/backend/tests/test_quint_versions.py::test_version_trace` | 通知の一時失敗後に再試行しない | 有限状態検査＋通知生成の実装適合性試験（実配送の再試行経路は未証明） |
| `XL-06` | 安全性 | 最初の認可後に取消が確定した呼出しは、上流引渡し前の最終確認で拒否する | `DB-1`、`CEDAR-1`、`FORWARD-1` | `grants.handoffTest` | `packages/backend/tests/test_quint_grants.py::test_grant_history[grants.handoffTest]` | 最初の認可後に確定した利用権取消を見落とす | 有限状態検査＋実装適合性試験 |

## 反例

| 反例 | 観測結果 |
| --- | --- |
| `CE-approval` | 早期合流を検出 |
| `CE-auth` | 上流呼出回数の増加を検出 |
| `CE-environment` | 許可結果の差を検出 |
| `CE-finalize` | 二件目の確定を検出 |
| `CE-notification` | 未配信を検出 |
| `CE-revocation` | 取消後のHTTP 403と上流呼出回数0を照合する |

## 失効競合

受信完了後、上流への送信前に最新の利用権を確認する。最終確認までに取消が確定した要求を拒否し、送信済みの処理は取り消さない。DBの確認と外部送信には共通のトランザクションがない。最終確認の後で取消が確定する場合、送信との原子性は保証範囲外とする。

## 受入条件から確定行と検査式をたどる

検証対象 `6ad2de6f49b4baabdaa45a59ca8a5aedb402d366`。重点2条件を全件再生。SQLiteの実装試験で、一般定理の証明と本番実測は対象外。
SQLはバインド値を除外。変更行は合成データの主キーと変更列で示す。

### REQ-066/AC-01/administrators.handoverTest

- 前提　登録済みの二人が同一セッションで権限を引き継ぐ
- 成功　付与・剥奪時のみ admin_roles の units と revision を変更し、監査を追加する
- 拒否　最後の管理者の剥奪は409、一般利用者の変更は403。確定行は不変
- 仮定　合成名簿を使用。逐次操作のため並行競合と外部名簿は対象外
- 有限モデル　`administrators.safe`。層間義務　管理者の単一領域内で完結
- 実装再生　`packages/backend/tests/test_quint_administrators.py::test_admin_role_handover[administrators.handoverTest]`　成功
- 検出した変異　最後の管理者の権限を剥奪できてしまう
- 変更影響　packages/backend/src/app/apis/organization/directory.py, packages/backend/src/app/apis/organization/metadata.py, packages/backend/src/app/apis/organization/unit_lifecycle.py, packages/backend/src/app/core/workspace.py, packages/tools/design/formal_case_model.py, packages/tools/design/requirement_model.py, packages/tools/testing/mutations/backend_routes.py

- `PUT /api/members/{subject}/admin-role` → `app.apis.organization.admin_roles.update_admin_role`
- `directory_tree`　列 id, revision, units　主キー ['id']　索引 {}　移行版 004
- 静的に抽出した関連更新　`app.apis.organization.directory.save_tree`　`packages/backend/src/app/apis/organization/directory.py:183`
- 静的に抽出した関連更新　`app.apis.organization.metadata.save_asset_tags`　`packages/backend/src/app/apis/organization/metadata.py:102`
- 静的に抽出した関連更新　`app.apis.organization.metadata.save_field`　`packages/backend/src/app/apis/organization/metadata.py:28`
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.asset_references`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:94`
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.retire`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:256`
- 静的に抽出した関連更新　`app.apis.provider.publish.configure_publication_policy`　`packages/backend/src/app/apis/provider/publish.py:133`
- 静的に抽出した関連更新　`app.core.admin_roles.save_admins`　`packages/backend/src/app/core/admin_roles.py:21`
- 操作1　HTTP 期待 409 / 実測 409　変更 0 行
  - [SQL 1](#sql-1)　`packages/backend/src/app/core/admin_roles.py:11 role_record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - [SQL 7](#sql-7)　`packages/backend/src/app/apis/organization/profiles.py:22 existing_account`
  - 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]`
  - 検査 `test_quint_administrators.py:44`　`listing.status_code == 403`
- 操作2　HTTP 期待 403 / 実測 403　変更 0 行
  - [SQL 1](#sql-1)　`packages/backend/src/app/core/admin_roles.py:11 role_record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]`
  - 検査 `test_quint_administrators.py:44`　`listing.status_code == 403`
- 操作3　HTTP 期待 200 / 実測 200　変更 2 行
  - [SQL 1](#sql-1)　`packages/backend/src/app/core/admin_roles.py:11 role_record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - [SQL 7](#sql-7)　`packages/backend/src/app/apis/organization/profiles.py:22 existing_account`
  - [SQL 8](#sql-8)　`packages/backend/src/app/apis/organization/admin_roles.py:38 update_admin_role`
  - [SQL 9](#sql-9)　`packages/backend/src/app/apis/organization/admin_roles.py:38 update_admin_role`
  - `audit_events('f076b4e8571a47629c7e789e5ab08483',)`　action, actor, asset_id, at, detail, environment, id, owner, project, request_id, target_subject
  - `directory_tree('admin_roles',)`　id: None → admin_roles, revision: None → 1, units: None → ["6cc9457cbb974210831f7bed3285a1d2", "admin"]
  - 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
- 操作4　HTTP 期待 200 / 実測 200　変更 0 行
  - [SQL 1](#sql-1)　`packages/backend/src/app/core/admin_roles.py:11 role_record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - [SQL 7](#sql-7)　`packages/backend/src/app/apis/organization/profiles.py:22 existing_account`
  - 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
- 操作5　HTTP 期待 200 / 実測 200　変更 2 行
  - [SQL 1](#sql-1)　`packages/backend/src/app/core/admin_roles.py:11 role_record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - [SQL 7](#sql-7)　`packages/backend/src/app/apis/organization/profiles.py:22 existing_account`
  - [SQL 8](#sql-8)　`packages/backend/src/app/apis/organization/admin_roles.py:38 update_admin_role`
  - [SQL 10](#sql-10)　`packages/backend/src/app/apis/organization/admin_roles.py:38 update_admin_role`
  - `audit_events('a52fb6b3788841278dcb4292d73c7753',)`　action, actor, asset_id, at, detail, environment, id, owner, project, request_id, target_subject
  - `directory_tree('admin_roles',)`　revision: 1 → 2, units: ["6cc9457cbb974210831f7bed3285a1d2", "admin"] → ["6cc9457cbb974210831f7bed3285a1d2"]
  - 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:44`　`listing.status_code == 403`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
- 操作6　HTTP 期待 403 / 実測 403　変更 0 行
  - [SQL 1](#sql-1)　`packages/backend/src/app/core/admin_roles.py:11 role_record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:44`　`listing.status_code == 403`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
- 操作7　HTTP 期待 409 / 実測 409　変更 0 行
  - [SQL 1](#sql-1)　`packages/backend/src/app/core/admin_roles.py:11 role_record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - [SQL 7](#sql-7)　`packages/backend/src/app/apis/organization/profiles.py:22 existing_account`
  - 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:44`　`listing.status_code == 403`
  - 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]`
  - 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]`
  - 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}`
- 変異 `admin-role`　`packages/backend/tests/test_quint_administrators.py:32` で HTTP 期待 409 / 実測 200 を検出

### REQ-027/AC-01/grants.handoffTest

- 前提　最初の認可後、受信中に別セッションが利用権の取消を確定する
- 成功　取消側だけが対象行の status と revision を更新する
- 拒否　最終確認で403。上流呼出し0回。拒否監査・呼出履歴・組織別集計だけを追加する
- 仮定　上流はモック。最終確認より後の取消と送信済み処理は対象外
- 有限モデル　`grants.safe`。層間義務　XL-06
- 実装再生　`packages/backend/tests/test_quint_grants.py::test_grant_history[grants.handoffTest]`　成功
- 検出した変異　最初の認可後に確定した利用権取消を見落とす
- 変更影響　packages/backend/src/app/apis/consumer/gateway.py, packages/backend/src/app/apis/consumer/keys.py, packages/backend/src/app/apis/organization/alerts.py, packages/backend/src/app/apis/organization/unit_lifecycle.py, packages/backend/src/app/authorization/invocation.py, packages/backend/src/app/core/credential_policy.py, packages/backend/src/app/core/offers.py, packages/backend/src/app/core/scoped_operation_compat.py, packages/backend/src/app/core/workspace.py, packages/tools/design/formal_case_model.py, packages/tools/design/requirement_model.py, packages/tools/testing/mutations/backend_routes.py

- `GET /api/invoke/{key}/{environment}/{project}/{tail:path}` → `app.apis.consumer.gateway.invoke`
- `access_rights`　列 applicant, approval_basis, approval_request_id, approval_revision, asset_id, decision_note, environment, id, project, reason, revision, stage, status, subject, submission　主キー ['id']　索引 {'ix_access_rights_asset_id_status': ['asset_id', 'status'], 'ix_access_rights_project_status': ['project', 'status'], 'ix_access_rights_status_asset_id': ['status', 'asset_id']}　移行版 001, 004, 006, 015, 020, 023
- 静的に抽出した関連更新　`app.apis.discover.apply.apply`　`packages/backend/src/app/apis/discover/apply.py:26`
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.move_record`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:39`
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.pending_steps`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:131`
- 静的に抽出した関連更新　`app.apis.provider.decide.decide`　`packages/backend/src/app/apis/provider/decide.py:30`
- 静的に抽出した関連更新　`app.core.grant_decisions.close_grant`　`packages/backend/src/app/core/grant_decisions.py:90`
- 静的に抽出した関連更新　`app.core.grant_decisions.decide_grant`　`packages/backend/src/app/core/grant_decisions.py:39`
- 静的に抽出した関連更新　`app.core.grant_decisions.initialize_grant`　`packages/backend/src/app/core/grant_decisions.py:14`
- 操作3　HTTP 期待 403 / 実測 403　変更 4 行
  - [SQL 11](#sql-11)　`packages/backend/src/app/core/access_token.py:82 resolve`
  - [SQL 3](#sql-3)　`packages/backend/src/app/core/workspace.py:32 retired_units`
  - [SQL 4](#sql-4)　`packages/backend/src/app/core/workspace.py:54 units`
  - [SQL 5](#sql-5)　`packages/backend/src/app/core/workspace.py:90 populate`
  - [SQL 6](#sql-6)　`packages/backend/src/app/core/workspace.py:103 populate`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 12](#sql-12)　`packages/backend/src/app/apis/consumer/gateway.py:56 invocation_asset`
  - [SQL 13](#sql-13)　`packages/backend/src/app/core/catalog.py:44 record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 14](#sql-14)　`packages/backend/src/app/authorization/invocation.py:27 authorize`
  - [SQL 15](#sql-15)　`packages/backend/src/app/authorization/invocation.py:29 authorize`
  - [SQL 16](#sql-16)　`packages/backend/src/app/core/credential_policy.py:80 minutes`
  - [SQL 16](#sql-16)　`packages/backend/src/app/core/credential_policy.py:80 minutes`
  - [SQL 17](#sql-17)　`packages/backend/src/app/core/credential_policy.py:153 check_operation`
  - [SQL 18](#sql-18)　`packages/backend/src/app/core/scoped_operation_compat.py:17 actual_global_rule`
  - [SQL 18](#sql-18)　`packages/backend/src/app/core/scoped_operation_compat.py:17 actual_global_rule`
  - [SQL 19](#sql-19)　`packages/backend/src/app/core/credential_policy.py:66 scoped_individual`
  - [SQL 20](#sql-20)　`packages/backend/tests/test_quint_grants.py:56 test_grant_history.<locals>.revoke_during_read`
  - [SQL 21](#sql-21)　`packages/backend/tests/test_quint_grants.py:60 test_grant_history.<locals>.revoke_during_read`
  - [SQL 13](#sql-13)　`packages/backend/src/app/core/catalog.py:44 record`
  - [SQL 2](#sql-2)　`packages/backend/src/app/core/auth.py:150 check_member`
  - [SQL 14](#sql-14)　`packages/backend/src/app/authorization/invocation.py:27 authorize`
  - [SQL 15](#sql-15)　`packages/backend/src/app/authorization/invocation.py:29 authorize`
  - [SQL 22](#sql-22)　`packages/backend/src/app/authorization/invocation.py:39 authorize`
  - [SQL 23](#sql-23)　`packages/backend/src/app/core/catalog.py:25 event`
  - [SQL 24](#sql-24)　`packages/backend/src/app/apis/consumer/gateway.py:270 invoke`
  - [SQL 25](#sql-25)　`packages/backend/src/app/apis/consumer/gateway.py:270 invoke`
  - [SQL 26](#sql-26)　`packages/backend/src/app/apis/consumer/gateway.py:270 invoke`
  - `access_rights('ec7ea8016bfa5430b08e71bf06e99652/finance/sandbox',)`　revision: 2 → 3, status: approved → revoked
  - `audit_events('f012c0a1274a42f9809e050a800a4e31',)`　action, actor, asset_id, at, detail, environment, id, owner, project, request_id
  - `invocation_logs('21c8ddbb1ff44bcb8d926d966b265673',)`　actor, asset_id, at, diagnostics, duration_ms, environment, key_id, method, operation, owner, project, request_id, status
  - `invocation_units('21c8ddbb1ff44bcb8d926d966b265673', 'finance')`　request_id, unit_id
  - 検査 `test_quint_grants.py:79`　`resp.status_code == step['response']`
  - 検査 `test_quint_grants.py:80`　`upstream.call_count - before == int(step['forwarded'])`
  - 上流呼出し　期待 0 / 実測 0
  - 検査 `test_quint_grants.py:83`　`(row['status'] if row else 'absent') == step['status']`
  - 検査 `test_quint_grants.py:86`　`portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']`
- 変異 `invocation-handoff`　`packages/backend/tests/test_quint_grants.py:79` で HTTP 期待 403 / 実測 200 を検出

## 変更箇所・SQL・検査式からの逆引き

- XL-06 → REQ-027/AC-01/grants.handoffTest
- `GET /api/invoke/{key}/{environment}/{project}/{tail:path}` → `app.apis.consumer.gateway.invoke` → REQ-027/AC-01/grants.handoffTest
- `PUT /api/members/{subject}/admin-role` → `app.apis.organization.admin_roles.update_admin_role` → REQ-066/AC-01/administrators.handoverTest
- `access_rights('ec7ea8016bfa5430b08e71bf06e99652/finance/sandbox',)`　revision: 2 → 3, status: approved → revoked → REQ-027/AC-01/grants.handoffTest
- `access_rights`　列 applicant, approval_basis, approval_request_id, approval_revision, asset_id, decision_note, environment, id, project, reason, revision, stage, status, subject, submission　主キー ['id']　索引 {'ix_access_rights_asset_id_status': ['asset_id', 'status'], 'ix_access_rights_project_status': ['project', 'status'], 'ix_access_rights_status_asset_id': ['status', 'asset_id']}　移行版 001, 004, 006, 015, 020, 023 → REQ-027/AC-01/grants.handoffTest
- `audit_events('a52fb6b3788841278dcb4292d73c7753',)`　action, actor, asset_id, at, detail, environment, id, owner, project, request_id, target_subject → REQ-066/AC-01/administrators.handoverTest
- `audit_events('f012c0a1274a42f9809e050a800a4e31',)`　action, actor, asset_id, at, detail, environment, id, owner, project, request_id → REQ-027/AC-01/grants.handoffTest
- `audit_events('f076b4e8571a47629c7e789e5ab08483',)`　action, actor, asset_id, at, detail, environment, id, owner, project, request_id, target_subject → REQ-066/AC-01/administrators.handoverTest
- `directory_tree('admin_roles',)`　id: None → admin_roles, revision: None → 1, units: None → ["6cc9457cbb974210831f7bed3285a1d2", "admin"] → REQ-066/AC-01/administrators.handoverTest
- `directory_tree('admin_roles',)`　revision: 1 → 2, units: ["6cc9457cbb974210831f7bed3285a1d2", "admin"] → ["6cc9457cbb974210831f7bed3285a1d2"] → REQ-066/AC-01/administrators.handoverTest
- `directory_tree`　列 id, revision, units　主キー ['id']　索引 {}　移行版 004 → REQ-066/AC-01/administrators.handoverTest
- `invocation_logs('21c8ddbb1ff44bcb8d926d966b265673',)`　actor, asset_id, at, diagnostics, duration_ms, environment, key_id, method, operation, owner, project, request_id, status → REQ-027/AC-01/grants.handoffTest
- `invocation_units('21c8ddbb1ff44bcb8d926d966b265673', 'finance')`　request_id, unit_id → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/apis/consumer/gateway.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/consumer/gateway.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/apis/consumer/keys.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/consumer/keys.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/apis/discover/apply.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/discover/apply.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/apis/organization/admin_roles.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/organization/admin_roles.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/apis/organization/alerts.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/organization/alerts.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/apis/organization/directory.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/organization/directory.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/apis/organization/members.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/organization/members.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/apis/organization/metadata.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/organization/metadata.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/apis/organization/profiles.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/organization/profiles.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/apis/organization/unit_lifecycle.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/organization/unit_lifecycle.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/apis/provider/decide.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/provider/decide.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/apis/provider/publish.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/apis/provider/publish.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/authorization/boundary.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/authorization/boundary.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/authorization/invocation.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/authorization/invocation.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/authorization/load.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/authorization/load.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/authorization/policy.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/authorization/policy.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/access_token.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/access_token.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/admin_roles.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/admin_roles.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/auth.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/auth.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/browser_session.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/browser_session.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/catalog.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/catalog.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/catalog_activity.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/catalog_activity.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/config.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/config.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/credential_policy.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/credential_policy.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/diagnostics.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/diagnostics.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/grant_decisions.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/grant_decisions.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/member_profiles.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/member_profiles.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/core/offers.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/offers.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/openapi.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/openapi.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/releases.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/releases.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/scoped_operation_compat.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/scoped_operation_compat.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/spec_yaml.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/spec_yaml.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/upstream_limits.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/upstream_limits.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/version_lifecycle.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/version_lifecycle.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/core/workspace.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/core/workspace.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/integrations/identity.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/integrations/identity.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/src/app/integrations/spec_archive.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/integrations/spec_archive.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/src/app/integrations/upstream.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/src/app/integrations/upstream.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/backend/tests/test_quint_administrators.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/tests/test_quint_administrators.py) → REQ-066/AC-01/administrators.handoverTest
- packages/backend/tests/test_quint_administrators.py::test_admin_role_handover[administrators.handoverTest] → REQ-066/AC-01/administrators.handoverTest
- [`packages/backend/tests/test_quint_grants.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/backend/tests/test_quint_grants.py) → REQ-027/AC-01/grants.handoffTest
- packages/backend/tests/test_quint_grants.py::test_grant_history[grants.handoffTest] → REQ-027/AC-01/grants.handoffTest
- [`packages/database/migrations/versions/v001_catalog.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/migrations/versions/v001_catalog.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/database/migrations/versions/v004_workspace.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/migrations/versions/v004_workspace.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/database/migrations/versions/v006_product_offers.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/migrations/versions/v006_product_offers.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/database/migrations/versions/v015_query_indexes.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/migrations/versions/v015_query_indexes.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/database/migrations/versions/v020_actionable_counts.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/migrations/versions/v020_actionable_counts.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/database/migrations/versions/v023_invocation_audit_snapshot.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/migrations/versions/v023_invocation_audit_snapshot.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/database/src/tsugite_db/models/access_rights.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/src/tsugite_db/models/access_rights.py) → REQ-027/AC-01/grants.handoffTest
- [`packages/database/src/tsugite_db/models/directory_tree.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/src/tsugite_db/models/directory_tree.py) → REQ-066/AC-01/administrators.handoverTest
- [`packages/database/src/tsugite_db/session.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/database/src/tsugite_db/session.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/logging/src/tsugite_logging/__init__.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/logging/src/tsugite_logging/__init__.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/tools/design/formal_case_model.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/tools/design/formal_case_model.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/tools/design/obligation_trace.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/tools/design/obligation_trace.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/tools/design/requirement_model.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/tools/design/requirement_model.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`packages/tools/testing/mutations/backend_routes.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/packages/tools/testing/mutations/backend_routes.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`tests/formal/administrators.qnt`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/tests/formal/administrators.qnt) → REQ-066/AC-01/administrators.handoverTest
- [`tests/formal/check.sh`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/tests/formal/check.sh) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`tests/formal/grants.qnt`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/tests/formal/grants.qnt) → REQ-027/AC-01/grants.handoffTest
- [`tests/formal/tables/access_rights.qnt`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/tests/formal/tables/access_rights.qnt) → REQ-027/AC-01/grants.handoffTest
- [`tests/formal/tables/directory_tree.qnt`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/tests/formal/tables/directory_tree.qnt) → REQ-066/AC-01/administrators.handoverTest
- [`tests/support/item_observations.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/tests/support/item_observations.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- [`tests/support/obligation_trace.py`](https://github.com/tsuji-tomonori/tsugite-api/blob/6ad2de6f49b4baabdaa45a59ca8a5aedb402d366/tests/support/obligation_trace.py) → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest
- 上流呼出し　期待 0 / 実測 0 → REQ-027/AC-01/grants.handoffTest
- 変異 `admin-role`　`packages/backend/tests/test_quint_administrators.py:32` で HTTP 期待 409 / 実測 200 を検出 → REQ-066/AC-01/administrators.handoverTest
- 変異 `invocation-handoff`　`packages/backend/tests/test_quint_grants.py:79` で HTTP 期待 403 / 実測 200 を検出 → REQ-027/AC-01/grants.handoffTest
- 操作1　HTTP 期待 409 / 実測 409　変更 0 行 → REQ-066/AC-01/administrators.handoverTest
- 操作2　HTTP 期待 403 / 実測 403　変更 0 行 → REQ-066/AC-01/administrators.handoverTest
- 操作3　HTTP 期待 200 / 実測 200　変更 2 行 → REQ-066/AC-01/administrators.handoverTest
- 操作3　HTTP 期待 403 / 実測 403　変更 4 行 → REQ-027/AC-01/grants.handoffTest
- 操作4　HTTP 期待 200 / 実測 200　変更 0 行 → REQ-066/AC-01/administrators.handoverTest
- 操作5　HTTP 期待 200 / 実測 200　変更 2 行 → REQ-066/AC-01/administrators.handoverTest
- 操作6　HTTP 期待 403 / 実測 403　変更 0 行 → REQ-066/AC-01/administrators.handoverTest
- 操作7　HTTP 期待 409 / 実測 409　変更 0 行 → REQ-066/AC-01/administrators.handoverTest
- 最初の認可後に確定した利用権取消を見落とす → REQ-027/AC-01/grants.handoffTest
- 最後の管理者の権限を剥奪できてしまう → REQ-066/AC-01/administrators.handoverTest
- 検査 `test_quint_administrators.py:32`　`result.status_code == state['response']` → REQ-066/AC-01/administrators.handoverTest
- 検査 `test_quint_administrators.py:35`　`me['admin'] == state[who]` → REQ-066/AC-01/administrators.handoverTest
- 検査 `test_quint_administrators.py:37`　`me['owners'] == me['projects'] == [state['project']]` → REQ-066/AC-01/administrators.handoverTest
- 検査 `test_quint_administrators.py:40`　`{r['subject'] for r in listing.json()['items'] if r['admin']} == {subjects[name] for name in sessions if state[name]}` → REQ-066/AC-01/administrators.handoverTest
- 検査 `test_quint_administrators.py:44`　`listing.status_code == 403` → REQ-066/AC-01/administrators.handoverTest
- 検査 `test_quint_grants.py:79`　`resp.status_code == step['response']` → REQ-027/AC-01/grants.handoffTest
- 検査 `test_quint_grants.py:80`　`upstream.call_count - before == int(step['forwarded'])` → REQ-027/AC-01/grants.handoffTest
- 検査 `test_quint_grants.py:83`　`(row['status'] if row else 'absent') == step['status']` → REQ-027/AC-01/grants.handoffTest
- 検査 `test_quint_grants.py:86`　`portal.get(url, headers=owner).raise_for_status().json()['published'] == step['listed']` → REQ-027/AC-01/grants.handoffTest
- 静的に抽出した関連更新　`app.apis.discover.apply.apply`　`packages/backend/src/app/apis/discover/apply.py:26` → REQ-027/AC-01/grants.handoffTest
- 静的に抽出した関連更新　`app.apis.organization.directory.save_tree`　`packages/backend/src/app/apis/organization/directory.py:183` → REQ-066/AC-01/administrators.handoverTest
- 静的に抽出した関連更新　`app.apis.organization.metadata.save_asset_tags`　`packages/backend/src/app/apis/organization/metadata.py:102` → REQ-066/AC-01/administrators.handoverTest
- 静的に抽出した関連更新　`app.apis.organization.metadata.save_field`　`packages/backend/src/app/apis/organization/metadata.py:28` → REQ-066/AC-01/administrators.handoverTest
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.asset_references`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:94` → REQ-066/AC-01/administrators.handoverTest
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.move_record`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:39` → REQ-027/AC-01/grants.handoffTest
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.pending_steps`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:131` → REQ-027/AC-01/grants.handoffTest
- 静的に抽出した関連更新　`app.apis.organization.unit_lifecycle.retire`　`packages/backend/src/app/apis/organization/unit_lifecycle.py:256` → REQ-066/AC-01/administrators.handoverTest
- 静的に抽出した関連更新　`app.apis.provider.decide.decide`　`packages/backend/src/app/apis/provider/decide.py:30` → REQ-027/AC-01/grants.handoffTest
- 静的に抽出した関連更新　`app.apis.provider.publish.configure_publication_policy`　`packages/backend/src/app/apis/provider/publish.py:133` → REQ-066/AC-01/administrators.handoverTest
- 静的に抽出した関連更新　`app.core.admin_roles.save_admins`　`packages/backend/src/app/core/admin_roles.py:21` → REQ-066/AC-01/administrators.handoverTest
- 静的に抽出した関連更新　`app.core.grant_decisions.close_grant`　`packages/backend/src/app/core/grant_decisions.py:90` → REQ-027/AC-01/grants.handoffTest
- 静的に抽出した関連更新　`app.core.grant_decisions.decide_grant`　`packages/backend/src/app/core/grant_decisions.py:39` → REQ-027/AC-01/grants.handoffTest
- 静的に抽出した関連更新　`app.core.grant_decisions.initialize_grant`　`packages/backend/src/app/core/grant_decisions.py:14` → REQ-027/AC-01/grants.handoffTest

### SQL 1

`packages/backend/src/app/core/admin_roles.py:11 role_record` → `SELECT directory_tree.id, directory_tree.units, directory_tree.revision FROM directory_tree WHERE directory_tree.id = ?` → REQ-066/AC-01/administrators.handoverTest

### SQL 2

`packages/backend/src/app/core/auth.py:150 check_member` → `SELECT portal_members.subject, portal_members.username, portal_members.project, portal_members.role, portal_members.deleted FROM portal_members WHERE portal_members.subject = ?` → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest

### SQL 3

`packages/backend/src/app/core/workspace.py:32 retired_units` → `SELECT directory_tree.id, directory_tree.units, directory_tree.revision FROM directory_tree WHERE directory_tree.id = ?` → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest

### SQL 4

`packages/backend/src/app/core/workspace.py:54 units` → `SELECT directory_tree.id, directory_tree.units, directory_tree.revision FROM directory_tree WHERE directory_tree.id = ?` → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest

### SQL 5

`packages/backend/src/app/core/workspace.py:90 populate` → `SELECT portal_members.subject, portal_members.username, portal_members.project, portal_members.role, portal_members.deleted FROM portal_members WHERE portal_members.subject = ?` → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest

### SQL 6

`packages/backend/src/app/core/workspace.py:103 populate` → `SELECT affiliations.subject, affiliations.unit_id, affiliations.title, affiliations.leader, affiliations.active FROM affiliations WHERE affiliations.subject = ?` → REQ-027/AC-01/grants.handoffTest, REQ-066/AC-01/administrators.handoverTest

### SQL 7

`packages/backend/src/app/apis/organization/profiles.py:22 existing_account` → `SELECT portal_members.subject, portal_members.username, portal_members.project, portal_members.role, portal_members.deleted FROM portal_members WHERE portal_members.subject = ?` → REQ-066/AC-01/administrators.handoverTest

### SQL 8

`packages/backend/src/app/apis/organization/admin_roles.py:38 update_admin_role` → `INSERT INTO audit_events (id, at, actor, target_subject, project, owner, asset_id, environment, action, detail, request_id, review_applicant, review_purpose, review_scope, review_next_stage) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)` → REQ-066/AC-01/administrators.handoverTest

### SQL 9

`packages/backend/src/app/apis/organization/admin_roles.py:38 update_admin_role` → `INSERT INTO directory_tree (id, units, revision) VALUES (?, ?, ?)` → REQ-066/AC-01/administrators.handoverTest

### SQL 10

`packages/backend/src/app/apis/organization/admin_roles.py:38 update_admin_role` → `UPDATE directory_tree SET units=?, revision=? WHERE directory_tree.id = ? AND directory_tree.revision = ?` → REQ-066/AC-01/administrators.handoverTest

### SQL 11

`packages/backend/src/app/core/access_token.py:82 resolve` → `SELECT api_keys.id, api_keys.mode, api_keys.config, api_keys.created, api_keys.digest, api_keys.project, api_keys.creator, api_keys.name, api_keys.kind, api_keys.scopes, api_keys.revoked, api_keys.revision FROM api_keys WHERE api_keys.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 12

`packages/backend/src/app/apis/consumer/gateway.py:56 invocation_asset` → `SELECT asset_routes.asset_id FROM asset_routes WHERE asset_routes.slug = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 13

`packages/backend/src/app/core/catalog.py:44 record` → `SELECT assets.id, assets.owner, assets.name, assets.summary, assets.tags, assets.auto_classified, assets.base_path, assets.spec, assets.offers, assets.release_note, assets.publication_request, assets.responsible, assets.targets, assets.policy, assets.removed_at, assets.published, assets.suspended, assets.version_root, assets.retirements, assets.revision, asset_routes_1.asset_id, asset_routes_1.slug FROM assets LEFT OUTER JOIN asset_routes AS asset_routes_1 ON assets.id = asset_routes_1.asset_id WHERE assets.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 14

`packages/backend/src/app/authorization/invocation.py:27 authorize` → `SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision FROM access_rights WHERE access_rights.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 15

`packages/backend/src/app/authorization/invocation.py:29 authorize` → `SELECT api_keys.id, api_keys.mode, api_keys.config, api_keys.created, api_keys.digest, api_keys.project, api_keys.creator, api_keys.name, api_keys.kind, api_keys.scopes, api_keys.revoked, api_keys.revision FROM api_keys WHERE api_keys.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 16

`packages/backend/src/app/core/credential_policy.py:80 minutes` → `SELECT credential_rules.id, credential_rules.limit_minutes, credential_rules.ops, credential_rules.revision FROM credential_rules WHERE credential_rules.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 17

`packages/backend/src/app/core/credential_policy.py:153 check_operation` → `SELECT api_keys.id, api_keys.mode, api_keys.config, api_keys.created, api_keys.digest, api_keys.project, api_keys.creator, api_keys.name, api_keys.kind, api_keys.scopes, api_keys.revoked, api_keys.revision FROM api_keys WHERE api_keys.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 18

`packages/backend/src/app/core/scoped_operation_compat.py:17 actual_global_rule` → `SELECT credential_rules.id, credential_rules.limit_minutes, credential_rules.ops, credential_rules.revision FROM credential_rules WHERE credential_rules.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 19

`packages/backend/src/app/core/credential_policy.py:66 scoped_individual` → `SELECT scoped_operation_rules.asset_id, scoped_operation_rules.environment, scoped_operation_rules.project, scoped_operation_rules.subject, scoped_operation_rules.ops, scoped_operation_rules.revision FROM scoped_operation_rules WHERE scoped_operation_rules.asset_id = ? AND scoped_operation_rules.environment = ? AND scoped_operation_rules.project = ? AND scoped_operation_rules.subject = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 20

`packages/backend/tests/test_quint_grants.py:56 test_grant_history.<locals>.revoke_during_read` → `SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision FROM access_rights WHERE access_rights.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 21

`packages/backend/tests/test_quint_grants.py:60 test_grant_history.<locals>.revoke_during_read` → `UPDATE access_rights SET status=?, revision=? WHERE access_rights.id = ? AND access_rights.revision = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 22

`packages/backend/src/app/authorization/invocation.py:39 authorize` → `SELECT access_rights.id, access_rights.asset_id, access_rights.project, access_rights.environment, access_rights.applicant, access_rights.subject, access_rights.decision_note, access_rights.submission, access_rights.stage, access_rights.reason, access_rights.status, access_rights.revision, access_rights.approval_basis, access_rights.approval_request_id, access_rights.approval_revision FROM access_rights WHERE access_rights.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 23

`packages/backend/src/app/core/catalog.py:25 event` → `SELECT assets.id, assets.owner, assets.name, assets.summary, assets.tags, assets.auto_classified, assets.base_path, assets.spec, assets.offers, assets.release_note, assets.publication_request, assets.responsible, assets.targets, assets.policy, assets.removed_at, assets.published, assets.suspended, assets.version_root, assets.retirements, assets.revision, asset_routes_1.asset_id, asset_routes_1.slug FROM assets LEFT OUTER JOIN asset_routes AS asset_routes_1 ON assets.id = asset_routes_1.asset_id WHERE assets.id = ?` → REQ-027/AC-01/grants.handoffTest

### SQL 24

`packages/backend/src/app/apis/consumer/gateway.py:270 invoke` → `INSERT INTO audit_events (id, at, actor, target_subject, project, owner, asset_id, environment, action, detail, request_id, review_applicant, review_purpose, review_scope, review_next_stage) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)` → REQ-027/AC-01/grants.handoffTest

### SQL 25

`packages/backend/src/app/apis/consumer/gateway.py:270 invoke` → `INSERT INTO invocation_logs (request_id, at, actor, owner, project, asset_id, environment, key_id, method, operation, status, duration_ms, diagnostics, period_rejection_ref, spec_release_number, spec_api_version, approval_basis, approval_request_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)` → REQ-027/AC-01/grants.handoffTest

### SQL 26

`packages/backend/src/app/apis/consumer/gateway.py:270 invoke` → `INSERT INTO invocation_units (request_id, unit_id) VALUES (?, ?)` → REQ-027/AC-01/grants.handoffTest
