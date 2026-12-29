# **提供者**は、**API**を出品するとき、**下書き**を登録できる
<!-- REQ-040 -->

## 背景

**提供者**は、接続先と仕様を用意する。

## なぜ必要か

接続情報と操作仕様を確認してから社内に公開するため。

## 決めた方針

<!-- AC-01 -->
新しい**API**を基本情報、商品説明、接続先と仕様の順に入力し、各段階を行き来して登録できる。**下書き**には環境別の接続先と**OpenAPI**を保存する。登録先の提供プロジェクトに権限を持つ場合だけ登録できる。

> Quint portalaccess.registerTest — 登録先の提供プロジェクトに権限を持つ場合だけ登録できる。
> Quint products.editTest — 文言変更と構造変更の後の公開状態・付与済みの権利を照合する。
> 実装検証 test_user_flow test_chapter10_validated_definition — 接続先の委任、保存されたOpenAPI、LambdaとHTTPSの転送内容を確認する。

<!-- AC-02 -->
提供チームは委任された環境別の接続先を選ぶ。Lambdaには呼び出し情報を渡し、HTTPSでは必要に応じてSecrets Managerの接続先用Bearerを使う。

> 実装検証 test_draft_keeps_settings_by_environment — 検証と本番の接続先だけを選び、準本番を未設定にした下書きの再編集で区別を保つ。
> 実装検証 test_save_public_destination test_lambda_adapter test_https_adapter — 提供者の画面で環境別の接続先を選び、保存後に選択を再表示する。Lambdaの呼び出し情報とHTTPS接続先のBearerは転送処理の単体試験で確認する。

<!-- AC-03 -->
提供チームは環境ごとに委任された接続先名を選ぶか、外部APIの公開HTTPSベースURLを指定する。公開URLは登録時に保存し、公開承認時と呼び出し時に公開IPだけに接続する。外部APIにポータルの資格情報と所属情報は送らない。

> Quint publictargets.destinationTest — 公開URLの保存、公開確認、指定先への転送と内部IP解決時の拒否を照合する。
> 実装検証 test_save_public_destination — 入力した環境別URLを再編集画面で確認する。

<!-- AC-04 -->
提供者は登録画面でAPI名を入力する。未入力または空白だけで保存や公開申請を選ぶと、API名の欄に入力を促す。

> 実装検証 test_save_public_destination test_create_requires_product_identifier — 表示のみ：必須の表示、入力欄へのフォーカス、保存前のエラーを確認する。

<!-- AC-05 -->
提供者が提供一覧から新規登録を始めて入力を破棄する場合は、登録を送信せず、開始した一覧の検索条件、ページ、登録ボタンのフォーカスを復元する。破棄を拒否した場合は入力を保持する。直接開いた登録画面は通常の提供一覧に戻る。

> 実装検証 test_product_identifier_retry — 表示のみ：提供一覧の登録操作から既存の登録画面へ移り、入力の確認・訂正では登録を送らない。第10編の登録開始を390・1280・1440pxの明暗で照合する。
> 実装検証 test_product_registration_cancel_restores_inventory — 表示のみ：390・1280・1440px幅の明暗両方と320px幅の暗色で、入力保持と中止を確認する。更新要求がなく、同じ検索条件とページ、結果の行、登録ボタンのフォーカスに戻る。低い画面で登録ボタンの配置が切り替わってもフォーカスを保つ。

<!-- AC-06 -->
提供者が提供するAPIの結果から既存商品を開くと、十分に広い画面では取得済みの同じ提供一覧のページを左に、その商品詳細を右に表示する。別の商品を選ぶと、選択表示と既存の詳細URLを同じ商品へ切り替える。幅390pxと共有URLの直接表示は商品詳細だけを表示する。戻るリンクは提供一覧の検索条件とページを保ち、選んだ行にフォーカスを戻す。同じ利用者と提供範囲で取得した一覧だけを使い、詳細を開くための一覧の再取得は行わない。

> 実装検証 test_inventory_detail_keeps_selected_results — 表示のみ：架空の提供者が二商品に絞った結果から1440px幅で別の行へ切り替え、既存の詳細IDを照合する。390pxと直接URLでは専用詳細を表示する。名前付きの戻りリンクで条件とフォーカスを戻し、詳細側で一覧を再取得しないことを確認する。
> 実装検証 test_provider_edit_returns_to_selected_inventory_row — 表示のみ：390pxと1440pxの明暗で、提供一覧のタグ、更新日、提供元、環境、公開状態を比較する。二ページ目の商品を開いて保存せずに戻り、検索語、提供環境、ページ、行のフォーカスを復元する。更新要求がないことを確認する。
> 実装検証 test_inventory_pair_requires_current_page_and_scope — 表示のみ：取得が遅れた応答、別一覧の応答、選んでいない商品や異なる詳細IDを使わず、主体と提供範囲が変わった一覧も表示しない。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_chapter10_definition.py::test_chapter10_validated_definition` / `validated-openapi-preview.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_draft_keeps_settings_by_environment` / `environment-connections-before-save.png` / `environment-connections-reopened.png`　必須条件 `mobile-dark` `mobile-light` `wide-dark` `wide-light`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_create_requires_product_identifier`

- 受入テスト `packages/backend/tests/test_quint_public_targets.py::test_public_destination`
- 公開操作 `portal/register` → `packages/backend/tests/test_quint_public_targets.py::test_public_destination`
- 公開操作 `portal/decide_publication_api_apis__key__publication_decisions_post` → `packages/backend/tests/test_quint_public_targets.py::test_public_destination`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_save_public_destination` / `public-url.png`

- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_inventory_detail_keeps_selected_results` / `inventory-detail-wide.png` / `inventory-detail-mobile.png`
- 受入テスト `packages/frontend/tests/test_inventory_selection.py::test_inventory_pair_requires_current_page_and_scope`
- 受入テスト `tests/e2e/browser/test_provider_edit_return.py::test_provider_edit_returns_to_selected_inventory_row` / `edit-return-compare.png` / `edit-return-before.png` / `edit-return-after.png`　必須条件 `mobile-dark` `mobile-light` `wide-dark` `wide-light`

- 受入テスト `tests/e2e/browser/test_product_identifier_retry.py::test_product_identifier_retry` / `identifier-format.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_product_registration_cancel.py::test_product_registration_cancel_restores_inventory` / `registration-cancel-320.png` / `registration-cancel-390.png` / `registration-cancel-1440.png` / `registration-cancel-390-light.png` / `registration-cancel-1440-dark.png` / `registration-cancel-1280.png` / `registration-cancel-1280-dark.png`
- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `draft.png`
- 受入テスト `packages/backend/tests/test_integrations.py::test_lambda_adapter`
- 受入テスト `packages/backend/tests/test_integrations.py::test_https_adapter`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_product_history`

## 却下した方針

入力途中の商品をカタログに掲載する方法は採用しない。

### 変更履歴

- 2026-12-29 AC-01・AC-05・AC-06 規則変更なし：test_user_flow、test_product_registration_cancel_restores_inventory、test_provider_edit_returns_to_selected_inventory_row で、提供一覧の検索欄を常に表示し、登録の中止や編集後に検索条件と選択行へ戻る手順を更新する。
- 2026-12-28 AC-01 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.registerTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-02 規則変更なし：再び開いた下書きで、公開範囲の委任先と編集画面の環境別設定を区別して確かめる。
- 2026-12-26 AC-01 規則変更なし：基本情報・商品説明・接続先と仕様の順に入力を分け、保存前に表示例を確認でき、定義の検証が始まっても保存ボタンが動かないようにした。

- 2026-12-23 AC-01 規則変更なし：下書き保存を含む共通試験で、保存・公開後に開き直した同じ商品の仕様内から在庫操作を選んで呼び出す。

- 2026-12-22 AC-01 規則変更なし：検証用接続先と同一レスポンスの版・変換済みYAML・実操作・明示入力例を6表示で照合する。旧定義を保持し、未申請の新しい下書きだけを保存する。

- 2026-12-23 AC-05 規則変更なし：提供一覧から登録を開始する第10編の場面を三つの幅の明暗で照合する。登録画面と既存の保存先を変えず、入力の確認と訂正では作成を送信しない。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-21 AC-05 規則変更なし：第10編の登録キャンセルと一覧復帰に1280pxの明暗を追加し、入力保持・無送信・同じ一覧位置を同じ場面で確認する。
- 2026-12-20 AC-05 規則変更なし：新規登録のキャンセルと一覧復帰を390・1440pxの明暗で撮影し、第10編の個別場面に割り当てる。
- 2026-12-19 AC-05 規則変更なし：test_product_registration_cancel_restores_inventory で幅390・1440pxの明暗ごとに入力の保持、無送信、一覧条件・フォーカスの復元を照合する。
- 2026-12-19 規則変更なし：商品全体の委任先と環境別の接続先を同じ下書きで区別して読み戻す。
- 2026-12-19 AC-02 規則変更なし：test_draft_keeps_settings_by_environment で環境別の下書きと再編集の設定を照合する。
- 2026-12-18 規則変更なし：商品を登録する共通導線の公開審査で、確定前の確認を試験の操作に加える。
- 2026-12-19 AC-06 規則変更なし：test_provider_edit_returns_to_selected_inventory_row で公開済みと下書きのタグ・更新日・提供元・環境・公開状態を同じ提供一覧で比較する。
- 2026-12-18 AC-06 規則変更なし：test_provider_edit_returns_to_selected_inventory_row で、提供商品の編集から保存せずに戻ると同じ検索条件、ページ、選択行のフォーカスを復元することを確認する。
- 2026-12-17 AC-06 提供者が既存商品の詳細を行き来する際に、同じ検索条件で取得した提供一覧から選び直せるようにする。狭幅、直接URLと既存の閲覧範囲は変えず、一覧への復帰位置を検証する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-14 AC-05 規則変更なし：320×640で登録を中止し、検索条件とページ、フォーカスを復元する。画面の高さを変えても同じ操作に留まる。

- 2026-12-13 AC-05 登録の中止後に検索条件と作業位置を失わず、入力破棄の確認と未送信を実画面で検証する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-02 規則変更なし：提供者が環境ごとに委任接続先を選び、保存後に確認する操作ガイドを既存の画面検査に対応付ける。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-25 53cf6ef で検証している環境別接続先の受入条件を追加した。

### 変更履歴

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-25 53cf6ef の接続先別の転送条件を補った。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 公開申請の導入に合わせ、確認者と掲載条件を更新した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 申請中の改名で審査を閉じ、再申請後に公開できることを検査する。
- 2026-12-01 AC-03 一般公開APIを出品できるよう、環境別のURL入力と転送時の接続条件を追加した。
- 2026-12-02 出品・再編集の受入テストで、保存済みAPI名の必須表示と空白の保存エラーを確認する。
- 2026-12-02 登録画面でAPI名を必須にし、保存前に入力漏れを確認できるようにした。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.registerTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.registerTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_portal_permissions_integration、test_portal_permissions_unit、test_product_history、test_public_destination が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。
