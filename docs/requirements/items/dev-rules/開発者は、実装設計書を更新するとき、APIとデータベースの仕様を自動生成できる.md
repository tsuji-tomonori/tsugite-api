# **開発者**は、**実装設計書**を更新するとき、**API**とデータベースの仕様を自動生成できる
<!-- REQ-085 -->

## 背景

**開発者**が参照する設計は、実装変更に追随する必要がある。

## なぜ必要か

APIの入出力やデータ操作と設計書の食い違いを減らすため。

## 決めた方針

<!-- AC-01 -->
**実装設計書**はOpenAPI、モデル、ソースの構文解析から生成する。和名は定義元で記述し、テーブルとAWSサービスのCRUD表を分ける。

> 実装検証 test_all_routes_inputs_outputs_and_cleanup test_crud_matrices_cover_all_routes_and_match_per_api_evidence test_unit_transfer_and_delete_crud — FastAPIの登録情報、モデル・SQLの定義と生成文書を照合する。

<!-- AC-02 -->
各PRでAPI・DB設計書を実装から再生成し、掲載版との差分を検査する。DB定義書の各テーブルから、物理名に対応する形式仕様を開ける。

> 実装検証 test_all_routes_inputs_outputs_and_cleanup test_database_definitions_link_each_table_model — 開発工程：再生成されるページとテーブル別の仕様へのリンクを照合する。

<!-- AC-03 -->
暗号技術台帳は認証実装と合成した配信設定から決定的に生成し、照合した公式資料、移行判断、回帰テストを用途ごとに参照できる。各PRで再生成して掲載版を照合し、評価と異なる暗号設定には再照合を求める。

> 実装検証 test_crypto_inventory_matches_published_page test_unreviewed_algorithm_requires_reassessment — 開発工程：再生成結果の一致と未評価の方式変更の拒否を確認する。

<!-- AC-05 -->
開発者はPythonでAPI・画面の権限と許可条件を定義する。CIはポータルのOpenAPIからCedarを再生成して配備原本と照合し、配布時にも同じ定義から生成する。

> 実装検証 test_generated_cedar_matches_openapi test_cedar_generation_reads_conditions_and_rejects_unknown_attributes — 開発工程：出力のバイト一致、条件変更の反映、未定義属性の拒否を確認する。

<!-- AC-06 -->
Cedarの権限一覧には、OpenAPIの認可定義に従ってアクションごとの許可条件、対象APIと画面を掲載する。商品APIの転送条件と専用の認証処理を使う経路も識別できる。

> 実装検証 test_cedar_permissions_match_openapi_and_routes — 開発工程：全ルート・画面の割り当てと掲載したCedar条件を認可定義に照合する。

<!-- AC-07 -->
画面仕様書は、ポータルの画面登録と認可定義から、分類・URL・親画面・閲覧権限・描画と読込の実装を掲載する。ログインの各状態と、ガイドにある操作例の手順・画面定義を参照できる。CIで掲載版と再生成結果を照合する。

> 実装検証 test_screen_specs_cover_registered_routes_and_guide_steps — 開発工程：登録画面と権限の全件、認証状態、ガイドの手順を掲載版と照合する。

<!-- AC-09 -->
開発者は画面から呼び出すAPIと、APIを呼び出す画面を相互に参照できる。画面と通信処理の実装をたどり、共通操作、対応を検出できなかった操作、送信先が動的な通信を区別して生成する。組織画面では登録ルート・操作部品・権限をたどり、手動送信ではキー選択時の送信先制限と任意URLを区別する。

> 実装検証 test_screen_api_usage_in_both_directions test_workspace_actions_and_manual_destinations — 開発工程：全画面と全APIの掲載、双方向の一致、共有処理と送信先未特定の表示を確認する。

<!-- AC-10 -->
画面仕様書からフロントエンドの起動・ビルドの実装を参照できる。各画面の入力・API応答から共有状態のキー、表示する部品までをコードから生成した表で確認できる。静的に特定できない箇所は区別する。

> 実装検証 test_screen_specs_cover_registered_routes_and_guide_steps test_screen_state_sources_and_components — 開発工程：全画面の表を確認し、検索入力・応答と並列取得したプロフィールの表示先を照合する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_screen_usage.py::test_observed_screen_usage` / `observed-audit.png`

- 受入テスト `packages/tools/tests/test_screen_specs.py::test_screen_specs_cover_registered_routes_and_guide_steps`
- 受入テスト `packages/tools/tests/test_screen_specs.py::test_screen_state_sources_and_components`

- 受入テスト `packages/tools/tests/test_crypto_inventory.py::test_crypto_inventory_matches_published_page`
- 受入テスト `packages/tools/tests/test_crypto_inventory.py::test_unreviewed_algorithm_requires_reassessment`

- 受入テスト `packages/tools/tests/test_design.py::test_all_routes_inputs_outputs_and_cleanup`
- 受入テスト `packages/tools/tests/test_design.py::test_crud_matrices_cover_all_routes_and_match_per_api_evidence`
- 受入テスト `packages/tools/tests/test_design.py::test_unit_transfer_and_delete_crud`
- 受入テスト `packages/tools/tests/test_design.py::test_database_definitions_link_each_table_model`

- 受入テスト `tests/architecture/tools/test_generated_files.py::test_generated_cedar_matches_openapi`
- 受入テスト `tests/architecture/tools/test_generated_files.py::test_cedar_generation_reads_conditions_and_rejects_unknown_attributes`

- 受入テスト `packages/tools/tests/test_design.py::test_cedar_permissions_match_openapi_and_routes`

- 受入テスト `packages/tools/tests/test_design.py::test_screen_api_usage_in_both_directions`

- 受入テスト `packages/tools/tests/test_screen_usage.py::test_workspace_actions_and_manual_destinations`

## 却下した方針

文書用の対応表を別に保守する方法や、正規表現でコードを解析する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-09 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：共通メニューから申請と監査を開く手順に合わせ、実際の通信と画面別API対応表を照合する。

- 2026-12-24 AC-01 規則変更なし：移管対象に加わった範囲別操作ルールの5表を静的照合する。移管先への書込がない単純廃止、元のルール削除と互換マーカーの後処理、事前確認の読取専用を区別する。

- 2026-12-24 AC-09 規則変更なし：プロジェクト一覧・ページ送りから利用権件数のGETを相互参照し、部署、プロジェクト詳細、その他の経路へ誤って帰属させない。

- 2026-12-23 AC-09 規則変更なし：担当部署のUTC実績のGETはリーダーの部署モニターだけに対応付ける。一覧・詳細・プロジェクト・旧URLで追加しないことを静的に照合する。

- 2026-12-21 AC-09 規則変更なし：test_screen_api_usage_in_both_directions と test_workspace_actions_and_manual_destinations で、所属集計と事前確認のGETを正しい画面・管理者のみに対応づける。test_unit_transfer_and_delete_crud で、既存の移管・削除のCRUDと、共有課題照会を含む事前確認の読取専用を照合する。

- 2026-12-20 AC-09 規則変更なし：利用状況で本人の有効な件数を取得するGETも、画面とAPIの対応を両方向から照合する。

- 2026-12-20 AC-09 規則変更なし：利用状況で所属先を絞る際に使う既存の利用申請と所属先のGETを、画面・API対応の双方向検査で独立して照合する。

- 2026-12-19 AC-09 規則変更なし：届いた申請と自分の申請には、そこで呼び出さない公開審査の確定APIを対応付けないことを照合する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-09 規則変更なし：所属の一括移管に伴い、4表の読取・作成・削除を各実装関数で照合する。

- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 実装と掲載版の差分検査を追加し、各テーブルから形式仕様を参照できるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-04 AC-03 暗号方式と移行判断の食い違いを各PRで検出するため、技術台帳を自動生成の対象に加えた。
- 2026-12-04 AC-05 ポータルと商品呼び出しの許可条件をPythonから配備物まで追跡できるようにした。
- 2026-12-04 AC-06 権限を変更したときに対象API・画面と許可条件を同じ定義から確認できるようにした。
- 2026-12-05 AC-07 画面の追加・変更を仕様書に反映し、閲覧権限と操作例を同じページで確認できるようにした。
- 2026-12-05 AC-01 移管先に追加する行の型と、単純削除では到達しない移管処理を区別してCRUD表に反映する。
- 2026-12-05 AC-09 画面またはAPIの変更が影響する箇所を、フロントエンドとバックエンドの実装から双方向に確認できるようにした。
- 2026-12-05 AC-01・AC-09 規則変更なし：Cognitoの認証実行を分類し、申請・監査画面の通信を静的候補と照合する。
- 2026-12-05 AC-09 規則変更なし：画面ごとの操作条件と手動送信の範囲を区別し、既存のブラウザー通信記録で組織操作の検出漏れを照合する。
- 2026-12-05 AC-06 規則変更なし：権限の説明をCedarコメントと共有し、対象画面の役割と画面仕様書へのリンクを掲載する。
- 2026-12-05 規則変更なし：画面仕様書の操作例はマニュアルのパス、手順番号と画面定義からたどる。
- 2026-12-05 チャットを独立画面に移したため、画面・API対応表の受入テストでホームとチャットを個別に照合する。
- 2026-12-06 AC-10 入力から画面表示までの対応と起動経路を実装から確認できるようにした。
- 2026-12-06 AC-10 役割別ホームから独立したチャットの入力、API応答、結果表示を照合する。
- 2026-12-27 AC-01 規則変更なし：移管で型を引き継ぐINSERTのSQL発行元を設計書に反映する。
