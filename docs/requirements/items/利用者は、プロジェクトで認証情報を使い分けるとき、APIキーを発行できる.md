# **利用者**は、**プロジェクト**で認証情報を使い分けるとき、**APIキー**を発行できる
<!-- REQ-018 -->

## 背景

**APIキー**には**共有キー**と**本人限定キー**がある。

## なぜ必要か

同じプロジェクトでも用途や利用者ごとに呼び出せる範囲を分けるため。

## 決めた方針

<!-- AC-01 -->
プロジェクトごとに複数発行できる。対象は承認済みAPI全体または指定APIとし、本人の利用権は本人限定キーで使う。従来キーの有効期間も最長60分とする。

> Quint entitlement.principalTest — 本人に限定した権利は別人・共有キー・システムから使えない。
> 実装検証 test_workspace_key_console test_scoped_keys_reach_https test_legacy_credential_inventory_and_independent_revocation — 旧キーの利用範囲や独立した失効を発行・呼び出しで確認する。
> 実装検証 test_key_and_mailbox_read_sets — 本人限定キーと同じプロジェクトの共有キーを混ぜ、別部署を含む四者の一覧の行と秘密値を含まない公開列を照合する。

<!-- AC-02 -->
ポータルの「APIキーを作成」では短期Bearer・アプリと、発行権限がある場合はシステムの各方式を切り替えられるようにし、キー自体を失効させるまで期限付きアクセストークンを取得できることを表示する。発行済みの固定キーも同じ一覧で識別・失効できる。アプリ認証は対象APIごとの許可操作と有効・失効の状態を示し、実行には利用者本人の許可も必要と案内する。

> 実装検証 test_key_directory_explains_each_method test_revoke_selected_key test_credentials_console — 表示のみ：発行窓口、方式別の行、失効操作と期限の案内を確認する。390pxでも発行したアプリの利用者・許可操作と期限を、秘密を表示せずに確認できる。

<!-- AC-03 -->
認証情報が複数プロジェクトにある場合、取得済みの一覧をプロジェクトで絞り、表示件数と全件数を確認できる。絞り込みと解除で追加取得や更新は行わず、再表示時の選択は同じ利用者に限る。狭い画面では認証情報を縦に並べ、横方向に移動せずに状態と対象APIを確認できる。明暗どちらでも失効表示の文字コントラストを4.5対1以上にする。

> 実装検証 test_filter_credentials_by_project test_filter_credentials_by_project_desktop_light test_filter_credentials_by_project_mobile_light test_filter_credentials_by_project_desktop_dark test_key_directory_restores_only_the_current_users_filter — 表示のみ：選択したプロジェクトと件数を2幅・2テーマで確認する。既知の取得済み一覧に対する絞り込みと解除だけで通信しないことと、再描画時に別人の選択を適用しないことを確認する。

<!-- AC-04 -->
環境指定に対応した発行画面は、商品と環境を一つ選ぶ状態から始める。複数商品や承認済みの全商品を指定する方法も選べる。環境を明示して認証情報を発行するときは、選んだ商品ごとに承認済みの環境を一つ指定する。本人用は本人または共有の利用権、プロジェクト共有は共有の利用権を使う。環境を明示した認証情報は同じ商品の別環境で使えない。ゲートウェイと転送直前で同じ制約を確認する。環境を指定しない既存の認証情報は従来の利用範囲を保つ。旧版が環境指定を判定できない場合、その認証情報ではどの商品も利用できない。発行前は選んだ承認済み環境の実効上限の最小値を表示し、対象を切り替えた際は再計算する。環境や上限が不明の場合は値を推定せず、その選択では発行しない。新形式の発行は互換版の段階配備を確認できるまでは書き込まない。発行と更新では最新の上限で判定する。発行結果は指定した環境・操作と有効期間を表示し、秘密値は利用者が選ぶまで表示しない。

> Quint credentialenvironments.environmentScopeTest — 両環境に承認済みの同じ商品で、旧来の認証情報は両方、明示指定の認証情報は指定した環境だけを許可する。
> 実装検証 test_issued_credential_only_calls_chosen_environment test_environment_scoped_credentials_mint_with_shortest_selected_limit test_scoped_issue_uses_current_environment_limit test_selected_environment_updates_credential_limit test_personal_app_demo_scope_before_issue test_leader_prepares_approved_system_credential_without_issuing test_manage_issued_credential — 本人Bearer、アプリ認証とリーダーのシステム認証で対象環境のみを許可し、既存の環境指定なしの認証情報は以前と同じ二環境を使えることを確認する。選択環境の実効上限は対象変更で再計算し、発行と更新が同じ最新上限に従うことを確認する。発行画面と結果は秘密を表示しない状態で照合する。

### 受入テスト

- 受入テスト `packages/backend/tests/test_read_sets.py::test_key_and_mailbox_read_sets`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_single_target_respects_owner_and_operation`
- 受入テスト `tests/e2e/browser/test_system_credential_lifecycle.py::test_leader_prepares_approved_system_credential_without_issuing` / `scoped-system-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_personal_app_demo_scope_before_issue` / `scoped-bearer-before-issue.png` / `scoped-bearer-receipt.png` / `scoped-app-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_credential_environments.py::test_replay_credential_environment_scope`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_issued_credential_only_calls_chosen_environment`　必須条件 `bearer` `app` `system`
- 公開操作 `portal/list_keys_api_keys_get` → `packages/backend/tests/test_credential_lifecycle.py::test_issued_credential_only_calls_chosen_environment`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_environment_scoped_credentials_mint_with_shortest_selected_limit`
- 受入テスト `packages/backend/tests/test_credential_lifecycle.py::test_scoped_credential_release_does_not_block_legacy_issue`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_scoped_issue_uses_current_environment_limit`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_manage_issued_credential`
- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_selected_environment_updates_credential_limit` / `credential-selected-environment-limit.png`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_key_directory_explains_each_method`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_revoke_selected_key`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_credentials_console` / `credentials.png` / `issued-app-mobile.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project` / `credentials-project-selected-390-dark.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project_desktop_light` / `credentials-project-selected-1440-light.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project_mobile_light` / `credentials-project-selected-390-light.png`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_filter_credentials_by_project_desktop_dark` / `credentials-project-selected-1440-dark.png`
- 受入テスト `packages/frontend/tests/test_required_people_credentials.py::test_key_directory_restores_only_the_current_users_filter`


- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `keys.png`
- 受入テスト `tests/e2e/aws/test_scoped_keys.py::test_scoped_keys_reach_https`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation`

## 却下した方針

本人への承認を共有キーでプロジェクト全体に広げる方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：共通の test_workspace_key_console で、部署の詳細から［メンバーを追加］を開く直前の操作も採取する。所属や権限の検証内容は従来どおり。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-04 規則変更なし：商品と環境を一つ選ぶ入口を先頭に置き、共有用と本人用の候補と実効上限を区別する。

- 2026-12-26 AC-02 規則変更なし：認証方式のタブと発行先に応じた表示条件を明記する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 AC-04：環境を明示した認証情報で同じ商品の別環境を拒否する。環境指定なしの認証情報、利用権による制約、秘密値の保管方法は変えない。判定が異なる版の混在時も、旧版が新形式の利用を拒否する。本人の承認済み環境だけに実効上限を提示し、発行・更新を同じ対象の最小値で制限する。

- 2026-12-21 規則変更なし：既存受入テスト test_workspace_key_console は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-14 AC-02 規則変更なし：test_credentials_console で発行処理の完了後に秘密を閉じ、390pxの一覧でアプリの利用者・操作・期限を確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-03：表示済みの認証情報の絞り込み・表示件数と狭幅・明暗の表示を独立した受入条件として追加した。認可・有効期限・操作権限は変えない。
- 2026-12-13 AC-02 規則変更なし：test_key_directory_explains_each_method で認証情報の状態と利用範囲を分け、全API対象でも個別の操作制限を見落とさないようにする。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：幅390pxで保存ボタンの最小高さ48pxと左内側余白24pxを照合する条件を保ち、変異検査でどちらが失敗したかを区別するため、test_workspace_key_console の失敗メッセージに識別タグだけを追加した。

- 2026-12-07 規則変更なし：test_credentials_console、test_workspace_key_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 規則変更なし：共通試験test_credentials_consoleで秘密の表示が閉じたことを確認してから失効操作の画面例を取得する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-12-02 AC-02 旧方式の発行フォームを廃止し、キーの一覧と発行窓口を一本化した。
- 2026-12-02 AC-02 失効の確定・取消条件を要件証跡の観測結果として記録する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-02 試験で利用者本人の照会の成功を待ってから、認証情報の発行・更新・失効を操作する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 受入テスト「credentials_console」、「workspace_key_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 認証情報の発行を専用画面から行い、中止後の再入力と発行後の一覧表示を受入テストで確認する。
- 2026-12-05 受入テスト「credentials_console・workspace_key_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_workspace_key_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：本人限定キーと同じプロジェクトの共有キーを混ぜ、別部署を含む四者の一覧の行と秘密値を含まない公開列を照合する。
