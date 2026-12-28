# **管理者**は、**API**のエラーを調べるとき、**運用ログ**から対象と復旧作業を確認できる
<!-- REQ-058 -->

## 背景

**運用ログ**をAPI、認可、チャットワーカー、推論モデル、DB移行、ポータル画面で使う。

## なぜ必要か

同じ503でも、一時的な通信障害と、片方のシステムにだけデータが残った状態では対応が異なる。

## 決めた方針

<!-- AC-01 -->
| level | 判定 | 例 |
| --- | --- | --- |
| INFO | 正常に処理した | カタログ取得 |
| WARN | 利用者が入力や権限を見直す必要がある | 入力不備、未認証、権限不足 |
| ERROR | サーバー・接続先・画面の処理で失敗した | DB接続失敗、予期しない描画例外 |
| CRITICAL | 運用担当者による復旧作業が必要と判明した | カタログの保存JSONの破損、Cognitoとポータル間の利用者削除の未完了 |

> 実装検証 test_http_log test_shared_record_levels_and_identifiers — HTTPの構造化ログと、ブラウザー・API・モデル共通の重要度および復旧指示を確認する。

<!-- AC-02 -->
サーバーの各イベントはCloudWatch Logs、画面内で起きたイベントはブラウザーコンソールに出力する。UTCの発生日時は `at`、発生元は `source`、原因は `reason` を見る。APIの呼び出しは `request_id` で応答ヘッダーの `X-Request-ID` と照合する。画面からのアクセスでは `screen` に画面IDを記録する。

> 実装検証 test_http_log test_screen_error_context test_model_worker_error_has_request_context — ログに必要な項目と復旧手順を実際の構造化ログで確認する。

<!-- AC-03 -->
`method` と `route` は呼び出したAPI、`asset_id` はカタログの商品、`operation` は転送先の操作や画面内の処理を示す。`actor_id` は操作した利用者またはシステム、`target_subject_id` は操作対象として特定した利用者を示す。該当しない項目や特定できない項目は null とする。認証ヘッダー、クエリ文字列、リクエスト本文、例外の自由記述は記録しない。

> 実装検証 test_http_log test_model_worker_error_has_request_context test_model_worker_privacy_guard_rejects_synthetic_text — ログに必要な項目と復旧手順を実際の構造化ログで確認する。

<!-- AC-04 -->
CRITICAL の `operator_action` には対象、照合するデータ、修正または再実行する操作、復旧の確認方法を日本語で記載する。API呼び出し履歴のJSONLには発生時の分類を引き継ぐ。旧形式の履歴は保存済みのHTTPステータスから分類し、当時記録していない画面や作業は null とする。

> 実装検証 test_member_partial_deletion — ログに必要な項目と復旧手順を実際の構造化ログで確認する。

<!-- AC-05 -->
利用者一覧を取得する際、外部名簿との通信や名簿サービスの障害で結果を確認できなければ503を返す。復旧後、管理者は同じページを再取得できる。招待先のアカウントを作成する前に名簿サービスが一時停止した場合も503を返し、復旧後に同じ利用者を招待できる。

> 実装検証 test_directory_temporarily_unavailable test_external_list_recovers_from_transient_errors test_account_creation_outage_can_be_retried — 外部名簿アダプターの一時障害を503で返し、同じ一覧取得・招待の再試行後に回復することをAPIで確認する。
> 実装検証 test_member_directory_retry_keeps_search_and_invitation — 業務画面：管理者がガイドから一覧を開き、503後も同じ検索と招待を再試行でき、同じ招待先が一件だけ表示されることを照合する。

<!-- AC-06 -->
アプリケーションの運用ログは共通の型で検証したJSONを1件ずつ出力する。運用担当者は、型から生成した項目表で項目名・和名・内容・出力条件・すべての列挙値を確認できる。

> 実装検証 test_writer_rejects_invalid_records test_log_document_matches_contract — 表示のみ：出力前の検証結果と、保存したログ項目表が型からの再生成結果と一致することを確認する。

<!-- AC-07 -->
管理者は、APIのメソッド・経路と配備するLambda関数から、出力され得るイベントと実装箇所を確認できる。登録されたAPI、配備設定、ログ出力の実装から一覧を再生成し、掲載版との差分を検査する。

> 実装検証 test_route_and_lambda_log_inventory test_published_log_inventory — 表示のみ：API本体と前段の認可を区別し、標準構成から再生成したログ一覧が掲載版と一致することを確認する。

### 受入テスト

- 受入テスト `packages/tools/tests/test_log_inventory.py::test_route_and_lambda_log_inventory`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_published_log_inventory`

- 受入テスト `packages/api-auth/tests/test_diagnostics.py::test_denial_audit_failure_reports_storage_error`
- 受入テスト `tests/e2e/aws/test_lambda_alerts.py::test_sns_error_delivery`

- 受入テスト `packages/logging/tests/test_logging.py::test_writer_rejects_invalid_records`
- 受入テスト `tests/architecture/logging/test_contract.py::test_log_document_matches_contract`

- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_directory_temporarily_unavailable`
- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_external_list_recovers_from_transient_errors`
- 受入テスト `packages/backend/tests/test_required_member_directory.py::test_account_creation_outage_can_be_retried`
- 受入テスト `tests/e2e/browser/test_member_profile_console.py::test_member_directory_retry_keeps_search_and_invitation` / `directory-retry.png`

- 受入テスト `packages/backend/tests/test_request_logs.py::test_http_log`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_member_partial_deletion`
- 受入テスト `packages/frontend/tests/test_screen_logs.py::test_screen_error_context`
- 受入テスト `packages/logging/tests/test_logging.py::test_shared_record_levels_and_identifiers`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_model_worker_error_has_request_context`　必須条件 `function-error` `transport-error`
- 受入テスト `packages/backend/tests/test_request_logs.py::test_model_worker_privacy_guard_rejects_synthetic_text`

## 却下した方針

すべての5xxを一律にCRITICALとする案では、担当者による復旧が必要なものを識別できない。

### 変更履歴

- 2026-12-28 AC-05 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-05 規則変更なし：test_member_directory_retry_keeps_search_and_invitation の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-21 規則変更なし：移管事前確認の移管先と一覧の集計対象キーをクエリログでマスクする。表示に使う値とログに残す情報を分ける。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01・AC-02・AC-03 規則変更なし：重要度と復旧指示、画面・モデルの役割・追跡ID、失敗理由・例外フレーム、質問本文の非記録を合成試験の別の観測点で確認する。
- 2026-12-10 AC-05 規則変更なし：一時503後に同じ条件で利用者一覧を再取得し、入力を失わず招待を一件だけ完了する操作ガイドと実画面試験を追加する。
- 2026-11-25 一時的な外部名簿障害と復旧後の再試行を再現できるようにした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-01 バックエンドの予期しない500では、秘密情報を含む例外本文を除き、失敗したファイル・行・関数まで確認する。
- 2026-12-01 利用者削除の障害ログの受入試験を、対象識別子からログイン名を解決する操作に合わせた。
- 2026-12-04 利用者の削除と記録の照合先を組織・管理のAPIに合わせた。
- 2026-12-04 AC-06 運用ログの出力と項目定義書を同じ型で照合し、独自形式の追加を検出する。
- 2026-12-04 障害時の例外・関数版・処理対象を同じ通知まで照合し、拒否記録の保存障害で例外を取り違えないことを確認する。
- 2026-12-05 AC-07 APIやLambdaごとの調査で、イベントの出力元を実装までたどれるようにした。
- 2026-12-05 障害ログ5種が同じS3ファイルに入る場合も、1通の通知から各要求ID・例外・ストリームを追跡できることを検証する。
- 2026-12-05 規則変更なし：既存の原因追跡の受入テストで、障害メールに同じLambda実行の通常ログが入ることも照合する。
- 2026-12-09 規則変更なし：外部名簿のクライアントを共通化し、一部削除に失敗したときの診断を同じ条件で確認する。
- 2026-12-23 CDK共通試験の初期状態に空の互換下限を追加し、配備時ログ一覧の観測をこれまでと同じ内容で続ける。
