# **利用者**は、**利用権**が有効なとき、**API**を呼び出すことができる
<!-- REQ-027 -->

## 背景

<!-- ADR DataZoneの公開・購読に対応するAPI商品と利用権 -->

<!-- 形式モデル recovery/interleavings.qnt -->

DataZoneの提供プロジェクト、公開カタログ、購読に対応させ、API商品を公開する組織と利用を承認された組織を別々に管理する。

ポータルは人と外部システムの両方から呼び出される。

## なぜ必要か

公開したAPIを、許可したプロジェクト・本人・環境に限って提供するため。

## 決めた方針

<!-- AC-01 -->
呼び出し元を識別し、商品・環境・プロジェクト・操作と公開範囲を照合する。権限取消、別環境、別プロジェクトの場合は転送しない。受信完了後の最終確認までに利用権の取消が確定した要求を拒否し、上流へ送信済みの処理は取り消さない。

> 実装検証 test_approved_scope_choices_follow_person_and_operation — 業務画面：通常の承認範囲で応答を確認し、利用権の取消後に一覧から対象が消えることを照合する。サーバーの転送直前の取消はQuintと実装検証で別に確認する。
> Quint invocationaccess.invocationTest — 承認済みで公開条件を満たし、停止していない所属先または本人専用プロジェクトで、GET・POST・PUT・PATCH・DELETEの各操作を転送できる。
> 実装検証 test_distributed_invocation_matches_requirement — 配布するCedarが参照する5つの真偽値の全32通りで、過剰許可・不足許可・評価エラーがないことを確認する。
> Quint grants.lifecycleTest — 掲載停止後も既存の利用権を使え、取消以降の転送が止まることを観測する。
> Quint grants.handoffTest — 最初の認可後、転送前に取消を確定し、HTTP 403と上流呼び出しがないことを照合する。
> 実装検証 test_business_examples — 転送前の取消で権限が失効し転送がないことと、承認時に一回だけ送ることを独立した業務例と比較する。
> 実装検証 test_adjacent_transitions — 承認の再送、上流の障害、取消との競合を含む連続二操作を生成し、最後の一操作まで応答と確定行を照合する。
> 実装検証 test_permission_influences — 呼出条件を一つだけ変えた組で許可と拒否を分け、実際の認可判定を確認する。
> 実装検証 test_revoke_cannot_be_misattributed — 開発工程：受信中の別取引による取消の確定行は、該当する再生の転送拒否にだけ対応させる。

<!-- AC-11 -->
利用権の商品、環境、プロジェクトのいずれかが異なる呼び出しを拒否する。

> 実装検証 test_approved_scope_choices_follow_person_and_operation — 業務画面：利用申請が承認された商品、プロジェクト、環境だけを実行欄の選択肢として表示することを確認する。異なる引数での拒否はQuintで確認する。
> Quint grants.scopeTest — 呼び出し対象を一つずつ変更し、転送回数を比較する。

<!-- AC-12 -->
個人の利用権で呼び出せる主体を、その利用権の本人に限る。

> 実装検証 test_approved_scope_choices_follow_person_and_operation — 業務画面：本人は個人として承認された商品を呼び出せ、別セッションの利用者には承認済み商品が出ない。主体の境界はQuintで確認する。
> Quint entitlement.principalTest — 本人、別人、共有キー、無人実行を個別に確認する。

<!-- AC-13 -->
利用者と認証情報の双方で許可された操作だけを実行できる。

> 実装検証 test_approved_scope_choices_follow_person_and_operation — 業務画面：同じ商品の照会と集計を切り替えると、許可した操作に応じた個人キーだけが選べる。許可の積集合はQuintでも確認する。
> Quint credentials.operationsTest — 片方または両方で許可がない場合の拒否を確認する。

<!-- AC-14 -->
所属と商品に適用した公開条件が合う場合に閲覧できる。

> Quint audience.visibilityTest — 条件の追加と解除、属性の親だけを指定した場合の可否を確認する。
> 実装検証 test_user_flow test_approved_calls_reach_upstream — 実行経路を通した実際の転送と拒否を検査する。

### 受入テスト

- 受入テスト `tests/architecture/core/test_decision_witness.py::test_revoke_cannot_be_misattributed`
- 受入テスト `packages/backend/tests/test_decision_replay.py::test_permission_influences`
- 受入テスト `packages/backend/tests/test_decision_replay.py::test_adjacent_transitions`
- 受入テスト `packages/backend/tests/test_decision_replay.py::test_business_examples`
- 受入テスト `tests/e2e/browser/test_approved_scope_choices.py::test_approved_scope_choices_follow_person_and_operation` / `approved-scope-menu.png` / `approved-scope-response.png` / `approved-scope-other.png` / `approved-scope-revoked.png`
- 受入テスト `packages/backend/tests/test_auth.py::test_browser_selected_legacy_key`
- 公開操作 `portal/issue_api_keys_post` → `packages/backend/tests/test_auth.py::test_browser_selected_legacy_key`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_invocation_equivalence.py::test_distributed_invocation_matches_requirement`
- 受入テスト `packages/tools/tests/test_requirement_formalization.py::test_invocation_reference_rule_covers_boundaries_and_isolates_environments`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/GET /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/POST /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/PUT /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/PATCH /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`
- 公開操作 `portal/DELETE /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_quint_cedar.py::test_invocation_permissions_integration`

- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `06-invoked.png`
- 受入テスト `tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_audience_policy`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`

## 却下した方針

認証に成功しただけで対象環境へ転送する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-14 規則変更なし：test_user_flow の共通手順では、カタログを開いた直後の検索欄から対象商品を探す。
- 2026-12-28 AC-01・AC-11・AC-12・AC-13・AC-14 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：test_approved_scope_choices_follow_person_and_operation の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 規則変更なし：test_browser_selected_legacy_key で従来の発行呼び出しと使用範囲を維持し、新しい環境指定の応答を旧形式の要求へ加えない。

- 2026-12-23 AC-14 規則変更なし：共通の利用フローで、再度開いた商品仕様から同じ在庫操作と認証情報を選び、HTTP 応答と実行 ID を照合する。

- 2026-12-20 AC-01 規則変更なし：既存5操作の転送前に判明した件数制限の種別を呼び出し記録に残す。許可・拒否およびHTTPの本文とヘッダーは変えない。

- 2026-12-20 AC-01 規則変更なし：利用権集計と転送前で共通の判定を使う。GET・POST・PUT・PATCH・DELETEの許可・拒否と上流への転送回数は従来の結合試験で照合する。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-18 規則変更なし：利用申請までの共通導線で、公開審査の確認を経てから利用申請できることを照合する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01・AC-11・AC-12・AC-13 規則変更なし：承認範囲と操作に対応したキー、本人と別アカウント、取消後の一覧を実画面で確認する。

- 2026-12-09 規則変更なし：権限照会と組織名簿を一括取得するため、従来キーで呼び出せる範囲を照合する。

- 2026-12-08 AC-01 最初の認可に成功した後でも、転送前の最終確認までに確定した利用権取消を反映する。
- 2026-12-08 規則変更なし：商品呼出Cedarの過剰許可・不足許可をrequest・期待値・実値で保存し、同じ配布物へ再生する。未登録操作と未分類式は全称照合前に拒否する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 商品の配布規則と独立した32条件の照合で、ポータルと同じ構文検査を使い、未定義の操作を検出する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 複数の公開条件を追加・解除した後の閲覧可否を検査する。シークレット更新後に旧世代による再試行が拒否されることを検査する。停止・範囲外・キー失効が重なる場合の判定を検査する。商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-12-01 利用権の拒否・許可を同一ログインのトレースIDで照合し、商品・環境・プロジェクトと、接続先のパラメータまたは例外情報を検査する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 呼び出し認可の単体試験で、OpenAPIから生成して配備するCedarを読み、既存のQuintの期待値と照合するようにした。
- 2026-12-04 商品呼び出しの全HTTPメソッドで形式行列の可否と上流への転送回数を照合する。
- 2026-12-05 AC-01 呼び出し対象メソッドをQuintに明示し、実装から操作が欠けても検証対象が同時に減らないようにした。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-06 商品呼び出しの認可で、配布規則が主体・商品IDを区別しないことと、全32条件の双方向一致を照合する。規則変更なし：検証範囲と反例の明示。
- 2026-12-07 規則変更なし：test_audience_policy、test_entitlement_policy、test_grant_history、test_invocation_permissions_integration、test_invocation_permissions_unit、test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-07 規則変更なし：REQ-027の独立参照規則をPython正本へ移し、sandbox・productionと他環境の承認有無を含む128決定で環境間非干渉を検査する。
- 2026-12-27 AC-01 規則変更なし：転送前の取消で権限が失効し転送がないことと、承認時に一回だけ送ることを独立した業務例と比較する。
- 2026-12-27 AC-01 規則変更なし：承認の再送、上流の障害、取消との競合を含む連続二操作を生成し、最後の一操作まで応答と確定行を照合する。
- 2026-12-27 AC-01 規則変更なし：呼出条件を一つだけ変えた組で許可と拒否を分け、実際の認可判定を確認する。
- 2026-12-27 AC-01 規則変更なし：開発工程：受信中の別取引による取消の確定行は、該当する再生の転送拒否にだけ対応させる。
- 2026-12-27 AC-01 規則変更なし：転送前後の取消と予約競合後の再認可、上限到達、呼出履歴を別接続と上流の代役で観測する。
