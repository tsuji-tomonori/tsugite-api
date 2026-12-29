# **利用者**は、**商品**の仕様を調べるとき、**API操作**を一覧で確認できる
<!-- REQ-031 -->

## 背景

**API操作**には、操作ごとに異なる入力と応答がある。

## なぜ必要か

操作数が多い商品でも必要な呼び出し方法をすぐに確認するため。

## 決めた方針

<!-- AC-01 -->
商品画面に操作の一覧を表示する。操作名を選ぶと、その行で入力と応答の仕様を確認できる。

> 実装検証 test_publish_and_apply_from_product_page test_docs_match_openapi_operations — OpenAPIの項目を正しく表示できるかは実際の画面で確認する。
> 実装検証 test_public_docs_parameter_examples_before_approval test_parameter_examples_do_not_widen_public_spec — 公開仕様で取得できるパスとクエリの入力例を、未承認でも型とともに確認できる。下書きや操作対象外の例をこの表示に加えず、ダウンロードした仕様と一致する。
> 実装検証 test_catalog_sku_spec_matches_direct_current_version — 用途検索と共有URLの双方から公開中の同じ商品版を開き、操作行で現行版のSKU入力例と応答スキーマを読む。利用条件や版履歴を開閉しても表示する仕様の版が変わらないことを、幅390px・1440pxの明暗で確かめる。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_product_publication.py::test_publish_and_apply_from_product_page` / `operations.png`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_docs_match_openapi_operations`
- 受入テスト `tests/e2e/browser/test_public_docs_parameter_examples.py::test_public_docs_parameter_examples_before_approval` / `warehouse-stock-public-path-example.png` / `warehouse-stock-public-limit-example.png` / `return-grading-public-path-example.png` / `return-grading-public-limit-example.png`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_parameter_examples_do_not_widen_public_spec`
- 受入テスト `tests/e2e/browser/test_catalog_sku_version.py::test_catalog_sku_spec_matches_direct_current_version` / `sku-catalog.png` / `sku-direct.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_publish_and_apply_from_product_page で、商品公開後は一覧の条件を直接指定し、対象商品の操作とレスポンスを詳細画面で確認する。
- 2026-12-28 AC-01 規則変更なし：test_publish_and_apply_from_product_page で、［提供するAPI］で［APIを登録］を待ち、利用申請の例は一覧のAPI名を選ぶ前に採取する。詳細でのレスポンス表示も引き続き照合する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：商品ページから本番を申請する共通試験で、撮影時に自動承認後の対象と「利用中」の行を対応付ける。
- 2026-12-27 AC-01 規則変更なし：商品ごとのページを切り替えても、現在の仕様と利用条件が同じ商品を指すことを確認する。
- 2026-12-26 AC-01 規則変更なし：test_catalog_sku_spec_matches_direct_current_version の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-18 AC-01 規則変更なし：関連する受入テストで、タスクボードの承認前確認を経て既存の審査・保存・表示の結果を照合する。

## 却下した方針

商品を代表する1操作だけを表示する方法は採用しない。

### 変更履歴

- 2026-12-17 AC-01 規則変更なし：用途検索と共有URLで同じ商品の公開中の版を開き、現行のSKU入力例と応答スキーマを読めることを実画面で確認する。
- 2026-12-14 規則変更なし：test_publish_and_apply_from_product_page の申請前の仕様確認を第04編の撮影と共通化し、応答仕様と実行不可の検査を維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-01 規則変更なし：公開仕様にあるパスとクエリの入力例を、操作の仕様欄に表示する。取得範囲と呼び出しの権限は変更しない。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_publish_and_apply_from_product_page でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-02 保存前の確認に合わせ、接続先・承認条件の展開と編集内容の確認を通る受入手順に更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品登録から公開・利用申請に進む受入試験で、必須を明示したAPI識別名の入力欄を指定する。
- 2026-12-02 商品公開の受入テストでは、定義ファイルのタイトルが必須のAPI名欄に反映されたことを確認して公開申請する。
- 2026-12-02 商品登録から公開・利用申請までの試験で、必須のAPI名を入力し候補から商品タグを選ぶ。
- 2026-12-02 商品登録時にタグの自動入力と取り消しを行っても、公開から利用申請まで進めることを受入テストで確認する。
- 2026-12-04 受入テスト「publish_and_apply_from_product_page」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「publish_and_apply_from_product_page」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_publish_and_apply_from_product_page の開始画面・操作先を更新し、従来の業務結果も照合する。
