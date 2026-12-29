# **監査担当**は、**API**の利用経緯を調べるとき、**業務監査**と**アクセスログ**を照合できる
<!-- REQ-056 -->

## 背景

**監査担当**は、公開・申請・判断と実行の記録を横断して調査する。

## なぜ必要か

誰がいつどの商品をどの権限で呼び出したかを再現するため。

## 決めた方針

<!-- AC-01 -->
**業務監査**と**アクセスログ**を**リクエストID**で結ぶ。提供元、主体、プロジェクト、環境、判断理由を追跡する。

> 実装検証 test_approved_calls_reach_upstream test_upstream_unavailable test_audit_attribution_and_reason — HTTP 502の業務監査とアクセスログを同じIDで照合する。監査担当の実画面で、成功した呼び出しの開始・終了から提供元・実行者・プロジェクト・環境を確認し、別IDで承認の対象と理由を確認する。
> 実装検証 test_audit_export_notice — 表示のみ：呼び出しの識別子と別の承認記録を区別し、保持していない公開版番号や審査との対応は推定しない。

<!-- AC-02 -->
管理者と監査担当は、監査履歴で全体の呼び出しを確認できる。監査履歴の詳細表はページをスクロールして末尾まで読める。公開・申請・承認は業務操作履歴から照合する。管理者・監査担当・担当リーダーが監査画面を開ける。リーダーの記録は担当範囲に限る。

> Quint portalaccess.auditTest — 管理者・監査担当・担当リーダーが監査画面を開ける。リーダーの記録は担当範囲に限る。
> Quint audit.auditLogTest — 監査画面は役割と呼び出し時点の帰属を照合する。
> 実装検証 test_auditor_cross_checks_exports — 同じリクエストIDに属する実際のログと業務監査を突き合わせる。

<!-- AC-03 -->
監査担当はPC幅とスマートフォン幅のどちらでも、ログイン後ホームから5操作以内で既知のリクエストIDのHTTPステータスと同じIDの開始・終了を照合できる。

> 実装検証 test_five_action_trace — 表示のみ：2件の呼び出しのうち選んだ1件の記録を照合する。

<!-- AC-04 -->
監査履歴と業務操作履歴は狭い画面でも同じタブから切り替えられる。両方でリクエストIDを、監査履歴では期間を、業務操作履歴では操作を最初から指定できる。監査履歴の追加の絞り込みは「詳細条件」で実行する。表が画面下端を超える件数なら、結果表に使う画面高の割合は、幅320×高さ640pxで52%以上、390×844pxで62%以上、1366×572pxで65%以上、通常のPC画面で70%以上とする。狭い画面では表内で横に移動し、見出しと列を対応させる。

> 実装検証 test_audit_list_area — 表示のみ：監査担当で320px・390px幅と高低二種類のPC幅を計測する。明暗で検索条件と保存、狭幅の横移動、既知IDの検索と業務操作履歴の同IDへの遷移を確かめる。高さに余裕がある画面では共通の見出し上の余白を保つ。

<!-- AC-05 -->
監査担当と管理者が取得した監査履歴の同じページからリクエストを選ぶと、広い画面では左にそのページの選択一覧、右に呼び出しの詳細を表示する。狭幅では詳細だけを表示する。監査履歴一覧への戻り先は検索条件・ページを保ち、最後に選んだ行へフォーカスを戻す。一覧を開いていない共有URLと担当範囲だけのリーダーには、従来どおり詳細だけを表示する。

> 実装検証 test_audit_detail_keeps_paired_history — 表示のみ：監査担当が22件から絞り込み後の二ページ目を開き、390px・1440pxの明暗で同じリクエストの詳細、一覧復帰とフォーカス、別コンテキストの直接URLを確認する。広幅では取得済みの別の行に切り替え、一覧の追加取得がないことを確認する。
> 実装検証 test_audit_list_retries_return — 表示のみ：二ページ目へ戻るときにHTTP 503なら、同じ検索条件と位置に再試行し、選んだリクエストへ戻る。HTTP 200で記録がなければ一覧の見出しへ戻り、別の行を選ばない。
> 実装検証 test_audit_pair_uses_only_the_selected_page test_audit_pair_ignores_old_detail_and_replaced_list — 表示のみ：監査担当と管理者、担当範囲だけのリーダー、別利用者の取得結果、直接URL、ページ外の選択を区別し、詳細一件の既存読込を保つ。別の行や戻った直後の遅い応答、別の検索結果が詳細の組合せを上書きしないことも確認する。

<!-- AC-06 -->
新規の転送は確定時の公開仕様と、実際に利用を許可した承認根拠を、根拠を確認できる場合に限り記録する。人による最終承認は別の監査IDで、現在その承認を閲覧できる場合だけ開く。自動承認は種別を明示し、過去の記録・不一致・転送前の拒否は推定せず未記録とする。本人詳細、一覧、JSON Linesに新しい項目は出さない。

> Quint invocationevidence.invocationEvidenceTest — 新版の公開や再観測で以前の実行記録を書き換えず、未転送の拒否では公開版と承認根拠を記録しない。
> 実装検証 test_audit_export_notice — 監査担当の画面で、実行IDと実行時の公開版、実際に適用した別IDの承認から対象と判断理由を確認する。通常のJSON Linesには詳細用の新項目を含めない。
> 実装検証 test_invocation_audit_uses_the_executed_release_and_final_approval test_invocation_audit_distinguishes_automatic_unknown_and_missing_release test_audit_detail_only_links_an_approval_within_current_business_scope test_audit_detail_displays_only_recorded_provenance test_all_invocation_methods_record_the_selected_personal_approval — 正常と上流失敗を転送時の版・承認に結び、再公開後も先の記録を変えない。未記録、拒否、旧アプリで更新した承認、版の不一致、自動承認を区別し、現在の業務監査範囲外の承認参照を返さない。

<!-- AC-07 -->
新規の実際に転送した呼び出しについて、確定した公開仕様そのもののinfo.versionを同一トランザクションの確定根拠から保存し、現在の仕様から推測しない。旧記録や転送前に拒否した呼び出しでは未記録のまま保持する。権限がある監査詳細だけで表示する。同じ実行IDを条件としたアクセスログと業務操作履歴の実ファイルを取得した場合、両結果と実際の件数を同一セッションで表示し、ダウンロード開始と端末の保存完了を区別する。個人ログ・通常のエクスポートへ新しい内部属性を追加しない。

> 実装検証 test_invocation_audit_uses_the_executed_release_and_final_approval test_invocation_audit_distinguishes_automatic_unknown_and_missing_release test_audit_export_notice test_audit_detail_displays_only_recorded_provenance — 実行当時の公開版のバージョンを保持して旧版の再利用・未記録・権限外を拒否し、同じIDの実ファイルと件数、条件切替時の消去を照合する。
> Quint invocationspec.specHistoryTest — 旧記録、転送前拒否、変更前後の実応答、個人画面と権限内の監査投影を独立した操作列で照合する。

### 受入テスト

- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_direct_audit_log_only_reuses_same_reader_and_unit`
- 受入テスト `packages/frontend/tests/test_log_navigation_boundaries.py::test_audit_log_list_discriminates_denied_missing_empty_and_result`
- 受入テスト `packages/frontend/tests/test_log_navigation_boundaries.py::test_audit_row_and_modified_link_are_independent`
- 受入テスト `tests/e2e/browser/test_audit_export_notice.py::test_audit_export_notice` / `audit-access-download-notice.png` / `audit-recorded-fields-only.png` / `audit-execution-download-notice.png` / `audit-approval-download-notice.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_audit_detail_keeps_paired_history` / `audit-pair.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_audit_list_retries_return` / `audit-list-retry-error.png` / `audit-list-retry-returned.png`　必須条件 `mobile-dark` `wide-light`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_audit_pair_uses_only_the_selected_page`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_audit_pair_ignores_old_detail_and_replaced_list`
- 受入テスト `tests/e2e/browser/test_audit_list_area.py::test_audit_list_area` / `audit-list-history.png` / `audit-list-operations.png`　必須条件 `small-dark` `mobile-light` `short-desktop` `desktop-dark`
- 受入テスト `tests/e2e/browser/test_audit_shortcut.py::test_five_action_trace` / `five-action-trace.png`
- 受入テスト `tests/e2e/browser/test_audit_shortcut.py::test_audit_attribution_and_reason` / `audit-call-attribution.png` / `approval-audit-reason.png`

- 受入テスト `packages/backend/tests/test_quint_invocation_evidence.py::test_invocation_evidence_history`
- 受入テスト `packages/backend/tests/test_quint_invocation_spec.py::test_invocation_spec_history`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_uses_the_executed_release_and_final_approval`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/DELETE /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/GET /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/PATCH /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/POST /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/PUT /api/invoke/{key}/{environment}/{project}/{tail:path}` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 公開操作 `portal/apply` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_uses_the_executed_release_and_final_approval`
- 公開操作 `portal/decide` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_uses_the_executed_release_and_final_approval`
- 公開操作 `portal/decidePersonal` → `packages/backend/tests/test_invocation_audit_snapshot.py::test_all_invocation_methods_record_the_selected_personal_approval`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_invocation_audit_distinguishes_automatic_unknown_and_missing_release`
- 受入テスト `packages/backend/tests/test_invocation_audit_snapshot.py::test_audit_detail_only_links_an_approval_within_current_business_scope`
- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_audit_detail_displays_only_recorded_provenance`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/backend/tests/test_governance.py::test_log_download_pages`
- 公開操作 `portal/access_logs_api_access_logs_get` → `packages/backend/tests/test_governance.py::test_log_download_pages`
- 公開操作 `portal/download_api_access_logs_download_get` → `packages/backend/tests/test_governance.py::test_log_download_pages`
- 公開操作 `portal/audit` → `tests/e2e/browser/test_requirement_flows.py::test_auditor_cross_checks_exports`

- 受入テスト `tests/e2e/aws/test_portal.py::test_upstream_unavailable`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_auditor_cross_checks_exports` / `trace-access-detail.png` / `trace-audit.png`
- 受入テスト `tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream`
- 受入テスト `packages/backend/tests/test_org_access.py::test_access_log_scopes`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_log_history`

## 却下した方針

別々の記録に照合できない識別子を付ける方法は採用しない。

### 変更履歴

- 2026-12-29 AC-04 規則変更なし：IDと期間または操作をすぐに指定できるようにし、画面寸法ごとに結果表の表示範囲を測定する。狭い画面では初期位置で先頭2列の末尾まで読めることを確認する。
- 2026-12-28 AC-02 規則変更なし：test_auditor_cross_checks_exports で、監査履歴とアクセス記録の突合を維持し、リクエストIDの利用者向け見本は利用者の一覧で採取する。
- 2026-12-28 AC-02 規則変更なし：test_auditor_cross_checks_exports で監査履歴とアクセス記録の照合を維持し、利用者向けアクセスログの画面例だけを利用者の試験へ移す。
- 2026-12-28 AC-02 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.auditTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-04 規則変更なし：監査履歴と業務操作履歴の切り替え中もタブの位置を保ち、操作間の余白と結果表の高さを実測する。
- 2026-12-26 AC-02 規則変更なし：監査履歴では閲覧できる名称と記録された識別子・実行時の版を区別し、同じ呼び出しを業務操作履歴で照合する。

- 2026-12-23 規則変更なし：test_project_and_shared_limits_reserve_together で実際に上流へ転送した429に限り、登録時のOpenAPI info.version「1.0」と既存の公開版・承認根拠を照合する。転送前の429には追加せず、本人詳細・NDJSONの従来の一致条件も保持する。

- 2026-12-23 規則変更なし：監査一覧の権限拒否・取得失敗・検索結果なし・記録表示と、別タブ操作の選択境界を単体試験でも照合する。

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-23 AC-06 規則変更なし：個別詳細に記録のない追加OpenAPI仕様値を未記録と表示する一方で、実行版番号と承認根拠の従来表示、本人詳細への非投影を維持する。

- 2026-12-23 AC-07 追加：実際に使用した仕様のバージョン値と対応する両保存開始結果を追加する。

- 2026-12-21 AC-01 規則変更なし：test_audit_export_notice の同一操作で第16編0秒の実行ID入力、8秒の開始・応答、13秒の別承認IDの理由を6表示で照合する。元映像の4秒は表示面の対応が確定していないため撮影済みにしない。
- 2026-12-22 AC-01 規則変更なし：監査担当が同じ実行IDと元の検索範囲でアクセス履歴へ戻り、関連しない記録を含めないことを確認する。再検索、画面遷移、再ログイン後に後着した古い組織構成・絞り込み候補・アクセスログの取得結果は破棄する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。
- 2026-12-21 AC-06：新規転送時に照合した公開版と適用された承認根拠を記録する。旧記録は推定せず、判断の参照は既存の業務監査の閲覧範囲で再判定する。

- 2026-12-21 AC-01 規則変更なし：監査担当が実行とは別の利用申請承認IDを選び、判断者と対象を実際の業務ファイルで照合する。第16編18秒の原画と赤枠を6条件で残す。

- 2026-12-21 AC-01 規則変更なし：呼び出しの識別子と別の承認記録を区別し、保持していない公開版番号や審査との対応は推定しない。出力形式や監査の閲覧範囲は変更しない。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-17 AC-05 規則変更なし：test_audit_list_retries_return で二ページ目から開いた詳細の復帰時にHTTP 503の一時障害と検索0件を区別し、明示的な再試行または見出しに戻る場合を確認する。

- 2026-12-16 AC-05 規則変更なし：詳細を開いた広幅で監査結果を選び直せるようにし、狭幅・共有URL・担当範囲のみは既存の専用詳細を保つ。四条件の個別画像と一覧に戻る操作を記録する。

- 2026-12-14 AC-04 規則変更なし：四つの表示条件で同じ論理名の画像をケースごとに別々に保存し、二つの一覧の画像と全条件の実行を証跡で確認する。
- 2026-12-14 AC-04 規則変更なし：二つの監査一覧で検索条件を閉じた最初の結果表の高さを実測し、ID照合と表内スクロールを追試する。見出し上の余白を詰めるのは高さの限られた場合だけとする。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：監査担当が呼び出しの主体・提供元・対象を追い、判断操作のIDから承認理由を確認する手順を追試する。

- 2026-12-07 規則変更なし：test_auditor_cross_checks_exports でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-05 番号選択した履歴の件数と順序、末尾からの読み飛ばしを同時刻のログで検証する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 権限の異なる閲覧者が続けて監査ログを照会する場合を検査する。
- 2026-11-29 接続先の停止を導入した 0f66df75 の応答と監査・アクセス記録の照合を受入先に加えた。
- 2026-11-29 AC-02 同一リクエストIDのアクセスログ詳細と業務操作履歴の両方を証跡に残す。
- 2026-11-29 AC-01 接続先停止時は実測した502応答、業務監査2行、対応するアクセス記録を本文に並べる。
- 2026-12-01 AC-02 規則変更なし：深いページでも監査履歴を同じ順序・閲覧範囲で取得できることを、照合・出力の受入テストで確認する。
- 2026-12-01 利用権の拒否・許可を同一ログインのトレースIDで照合し、商品・環境・プロジェクトと、接続先のパラメータまたは例外情報を検査する。
- 2026-12-02 AC-02 規則変更なし：同じ記録の全項目と操作を画面全体で撮影できることを検証する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-02 監査の照合時に操作で絞り込んだ結果も追試する。
- 2026-12-03 規則変更なし：業務操作履歴の表示時刻を、元の記録を東京時刻に換算した値と照合する。
- 2026-12-04 AC-02 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 受入テスト「auditor_cross_checks_exports」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 AC-03 規則変更なし：既存の監査範囲で一覧から対象の業務操作を直接選べるようにした。
- 2026-12-21 規則変更なし：認可モデル portalaccess.auditTest の既存監査入口に停止理由の専用取得を登録する。対象ごとの資格は停止理由の形式モデルで別に照合する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.auditTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.auditTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 受入テスト「auditor_cross_checks_exports」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 操作開始・判断前・完了の全画面を、役割・画面幅・コミットとともに受入テストで保存する。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_log_history、test_portal_permissions_integration、test_portal_permissions_unit が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-02 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。
