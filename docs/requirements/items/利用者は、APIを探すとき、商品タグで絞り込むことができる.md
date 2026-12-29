# **利用者**は、**API**を探すとき、**商品タグ**で絞り込むことができる
<!-- REQ-008 -->

## 背景

**商品タグ**を使って、複数の提供元にまたがる商品を用途別に探したい。

## なぜ必要か

例えば棚卸に使えるAPIを探すとき、商品名や操作名を覚えていなくても候補を選べるようにするため。

## 決めた方針

<!-- AC-01 -->
提供者は登録・編集時に複数のタグを入力できる。カタログと提供一覧には、閲覧できる検索結果のタグを候補として表示する。タグを選ぶと、キーワードと提供環境の条件も満たす完全一致の商品だけを表示する。

> Quint portalaccess.providerTest — 提供者が登録・編集画面と保存前のプレビューを利用できる。
> 実装検証 test_catalog_tag_selection test_publish_and_apply_from_product_page test_catalog_demo_search_tags_comparison — 表示のみ：商品メタデータを保存し、選んだタグと一致する一覧・候補・件数をAPI応答と画面で確認する。

<!-- AC-02 -->
提供者がタグを入力しなかった商品は、最終承認時に商品名・説明・OpenAPIと分類辞書の説明を照合して複数のタグを付ける。該当がなければ空欄にする。自動タグは再公開時に再分類し、手動指定は保持する。管理者は属性一覧でタグ名と代表語を版管理し、公開済み商品の検索結果は次の公開まで維持する。

> Quint producttags.classifyTest — 最終承認・辞書更新・再公開・手動修正を経たタグと検索件数をAPIで照合する。
> 実装検証 test_catalog_reclassifies_only_on_publication — 分類辞書を属性一覧で保存し、再公開までは旧タグ、再公開後に新しい自動タグで同じ商品を見つけられることを確認する。手入力のタグは維持し、分類に合わない商品には付けない。
> 実装検証 test_classification_metadata — 分類辞書の更新権限と古い版による変更の拒否を照合する。

<!-- AC-03 -->
提供者はタグ名や代表語で候補を探し、候補の選択や入力の確定でタグを追加し、個別に削除できる。管理者は新しい手動タグを辞書の語に限定できる。既定では未登録タグを許可し、設定を変更しても商品の既存タグを保持する。

> Quint producttags.restrictTest — 制限を有効にした後の追加拒否と既存商品のタグを照合する。
> 実装検証 test_publish_and_apply_from_product_page — 表示のみ：代表語による候補とタグの個別追加・削除を確認する。

<!-- AC-04 -->
提供者は登録・編集の途中で「入力内容からタグを自動入力」を押すと、入力済みのAPI名・用途と説明・OpenAPIから公開時と同じ辞書・規則で分類したタグを確認できる。既存のタグと入力途中の語を保持し、未選択の候補だけを上限まで追加する。提供者は保存前に不要な候補を削除でき、ボタン操作だけでは商品を保存しない。

> Quint producttags.previewTest — 下書きと公開済み商品で現時点の辞書を使って候補を取得しても、保存済みの版とタグを維持する。
> 実装検証 test_publish_and_apply_from_product_page — 業務画面：提供ガイドから商品登録を開き、既存タグを残して自動候補を追加し、再実行で追加がなく、保存前に不要な候補を削除できることを確認する。保存の副作用はQuintの照合を維持する。
> 実装検証 test_tag_preview — 登録前のタグ候補の作成権限とカタログが変わらないことを確認する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_catalog_demo_scenes.py::test_catalog_demo_search_tags_comparison` / `catalog-demo-compared.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_unit`
- 受入テスト `packages/backend/tests/test_quint_cedar.py::test_portal_permissions_integration`

- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_tag_preview`
- 公開操作 `portal/previewTags` → `packages/backend/tests/test_catalog_tags.py::test_tag_preview`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `tag-preview.png`


- 受入テスト `packages/backend/tests/test_quint_product_tags.py::test_publication_tag_search`
- 受入テスト `tests/e2e/browser/test_catalog_reclassification.py::test_catalog_reclassifies_only_on_publication` / `classification-dictionary-saved.png` / `classification-before-republish.png` / `classification-after-republish.png`
- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_classification_metadata`
- 公開操作 `portal/workspace_api_workspace_get` → `packages/backend/tests/test_catalog_tags.py::test_classification_metadata`
- 公開操作 `portal/save_asset_tags_api_workspace_product_tags_put` → `packages/backend/tests/test_catalog_tags.py::test_classification_metadata`


- 受入テスト `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `tag-filter.png`

- 受入テスト `packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation`
- 受入テスト `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 受入テスト `packages/backend/tests/test_http_contract.py::test_health_config_and_suspension`
- 公開操作 `portal/catalog` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/catalogPage` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/detail` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/edit_api_apis__key__put` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/publish` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/register` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/decide_publication_api_apis__key__publication_decisions_post` → `packages/backend/tests/test_catalog_tags.py::test_catalog_tag_selection`
- 公開操作 `portal/publication_requests_api_publication_requests_get` → `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page`
- 公開操作 `portal/key_assets_api_key_assets_get` → `packages/backend/tests/test_required_credentials.py::test_legacy_credential_inventory_and_independent_revocation`
- 公開操作 `portal/chat_result_api_chat_get` → `packages/backend/tests/test_chat_api.py::test_async_chat_resolves_public_product_through_worker`
- 公開操作 `portal/set_suspension` → `packages/backend/tests/test_http_contract.py::test_health_config_and_suspension`

### 変更履歴

- 2026-12-29 AC-01・AC-02・AC-03・AC-04 規則変更なし：test_catalog_demo_search_tags_comparison、test_catalog_reclassifies_only_on_publication、test_publish_and_apply_from_product_page で、公開後のタグと再分類を一覧のタグ欄から直接確認し、絞り込みの解除操作を確かめる。
- 2026-12-28 AC-01・AC-03・AC-04 規則変更なし：test_publish_and_apply_from_product_page で、［提供するAPI］で［APIを登録］を待ち、利用申請の例は一覧のAPI名を選ぶ前に採取する。詳細でのレスポンス表示も引き続き照合する。
- 2026-12-28 AC-01 規則変更なし：共通の認可モデルにログイン後の動画取得を追加した。portalaccess.providerTest で従来の操作権限を照合する。
- 2026-12-28 規則変更なし：商品ページから本番を申請する共通試験で、撮影時に自動承認後の対象と「利用中」の行を対応付ける。
- 2026-12-26 AC-01 規則変更なし：カタログではタグと環境の条件を並べ、タグの比較と再検索を同じ一覧で行えるようにした。

- 2026-12-21 AC-01 規則変更なし：第2編9・13秒のタグの完全一致と、絞った二件の提供環境・利用状態を同じ実画面で確認する。

- 2026-12-21 規則変更なし：共有の portalaccess に組織集計と移管・廃止の管理者専用の読み取りを登録し、この要件で扱う従来の許可範囲は変えない。

- 2026-12-21 規則変更なし：共有の portalaccess に停止理由の専用監査入口を登録し、この要件の許可範囲は維持する。

- 2026-12-20 規則変更なし：共通認可の経路一覧に本人の有効な利用権を集計する読み取りAPIを登録する。既存の許可条件は変えない。

- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。
- 2026-12-27 AC-04 規則変更なし：登録前のタグ候補の作成権限とカタログが変わらないことを確認する。
- 2026-12-27 AC-02 規則変更なし：分類辞書の更新権限と古い版による変更の拒否を照合する。
- 2026-12-27 AC-01 規則変更なし：共有する権限判定の応答コードの検査式に識別子を付け、公開審査の判定の取り違えを区別する。

## 却下した方針

OpenAPIの操作タグを商品分類に流用すると、提供者が商品を分類するために操作仕様を書き換える必要があるため採用しない。

### 変更履歴

- 2026-12-23 規則変更なし：提供元への明示共有問い合わせの2画面と7操作を共有認可モデル portalaccess に登録する。管理者のみ割当を行い、他の既存経路の許可範囲は変更しない。

- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-02 規則変更なし：実画面で分類辞書の保存と再公開前後のタグ検索を照合する。
- 2026-12-10 AC-04 規則変更なし：試験が観測する範囲を明記し、既存の業務画面の追試を受入条件に結び付ける。
- 2026-12-09 規則変更なし：認証に使える商品の取得を共通化し、利用者から見える商品を照合する。

- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-28 提供者が付けた分類名から業務に合うAPIを選べるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品タグの取得関数名を統一し、カタログの両方の検索操作で同じ絞り込みを確認する。
- 2026-11-29 商品登録から公開・利用申請に進む受入試験で、必須を明示したAPI識別名の入力欄を指定する。
- 2026-12-01 商品を検索するチャットの受入試験で、受付時の認証セッションが検索ワーカーに引き継がれることを照合する。
- 2026-12-01 分類辞書を管理し、公開時に商品内容から複数の業務タグを付けられるようにした。
- 2026-12-01 非同期の商品検索から元の質問を集計できることを検証し、受付とワーカーの版間互換性を維持する。
- 2026-12-02 商品公開の受入テストでは、定義ファイルのタイトルが必須のAPI名欄に反映されたことを確認して公開申請する。
- 2026-12-02 分類辞書で入力候補を案内し、管理者が商品の新しい手動タグを制限できるようにした。
- 2026-12-02 商品を登録する前に分類結果を確認し、タグを調整できるようにした。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-04 AC-01 認可の要件から生成した同じ判定を単体と結合で再生する。
- 2026-12-04 受入テスト「publish_and_apply_from_product_page」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 月間p95の取得を認証済み利用者の経路に追加し、共有する認可モデルの portalaccess.providerTest で権限境界を照合する。
- 2026-12-05 商品の共有送信枠の参照・設定を提供元の経路に追加し、portalaccess.providerTest の許可範囲を照合する。
- 2026-12-05 作成専用画面に対応する認可対象を追加し、既存の利用者と管理者の権限で検証する。
- 2026-12-05 受入テスト「publish_and_apply_from_product_page」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 共有する認可モデルにチャットと管理対象者の詳細を追加し、この要件の許可範囲を再確認した。
- 2026-12-05 旧版の提供終了操作を提供者の担当範囲に追加し、対象環境・終了日時・移行先の入力を形式モデルで確認する。
- 2026-12-07 規則変更なし：test_portal_permissions_integration、test_portal_permissions_unit、test_publication_tag_search が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
