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
