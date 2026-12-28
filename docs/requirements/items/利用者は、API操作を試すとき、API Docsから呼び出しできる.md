# **利用者**は、**API操作**を試すとき、**API Docs**から呼び出しできる
<!-- REQ-009 -->

## 背景

**API Docs**には環境と認証情報の選択肢がある。

## なぜ必要か

仕様と実際の応答を同じ画面で照合するため。

## 決めた方針

<!-- AC-01 -->
許可された環境・キー・操作を選び、応答コード、本文、リクエストIDを確認できるようにする。承認済みの利用権があり、使える認証情報がまだない場合は、操作の実行時にその商品専用の個人認証情報を発行する。API Docsでは既存または発行した認証情報を使ってOAuthトークン交換を行い、短期トークンで呼び出す。サーバー側でも同じ利用権を検証し、利用者のログイントークンだけでの転送は拒否する。

> Quint entitlement.principalTest — 本人に限定した権利は別人・共有キー・システムから使えない。
> 実装検証 test_trial_uses_approved_environments_and_reuses_personal_credential — 実際の画面・トークン交換のエラー形式・利用申請への導線を確認する。

<!-- AC-02 -->
操作の仕様と実行欄を横に並べ、狭い画面では縦に並べる。本文の入力例、端末への履歴保存、実行ボタンは本文欄の左端にそろえて別々の行に置き、保存の説明が折り返しても間隔を保つ。OpenAPI定義をYAMLでダウンロードできる。入力例のボタンは定義に記載した値を実行欄に転記する。利用申請は専用画面で行う。入力欄には必須・任意を示し、送信中は実行中の文言を表示し、その右にボタンの文字と同じ色の砂時計を添える。実行後はURLと本文を反映したcurlコマンドをコピーできる。コピーと業務操作履歴のボタンは折り返し時も16pxの間隔を保ち、コピー成功時は完了の文言の先頭にチェックマークを表示する。認証トークンはシェル変数で参照する。

> 実装検証 test_openapi_key_console test_wrapped_history_label_keeps_action_rows — 表示のみ：実行欄の各操作の座標と、狭い幅で説明が折り返したときの配置を照合する。
> 実装検証 test_busy_icon_follows_button_color test_api_docs_runs_and_copies_curl — 実際の画面・トークン交換のエラー形式・利用申請への導線を確認する。

<!-- AC-03 -->
リクエスト本文、レスポンス、データモデルの各スキーマを整形したJSONで表示する。ライト・ダークの両テーマでキー、文字列、数値、真偽値、nullを色分けし、コピー時も元の字下げと内容を保つ。

> 実装検証 test_schema_block_preserves_json_tokens test_schema_colors_and_native_copy — 表示のみ：リクエスト、レスポンス、モデルそれぞれの5種類の色と両テーマの切替を照合し、ドラッグとブラウザーのコピー後に元のJSONを確認する。

<!-- AC-04 -->
トークン交換で未対応の方式を指定した場合はHTTP 400と `unsupported_grant_type`、トークン種別が不正な場合はHTTP 400と `invalid_request` を返す。利用者は応答の `error_description` で入力のどこを見直すか確認できる。

> 実装検証 test_oauth_exchange_form_accepts_only_documented_token_types — 実際の画面・トークン交換のエラー形式・利用申請への導線を確認する。
> 実装検証 test_api_docs_shows_exchange_error_description — 業務画面：短期認証で実行する通常の操作に対し、二つのHTTP 400応答を合成し、理由を表示して業務APIを呼ばず、正常に戻ると呼び出せることを確かめる。

<!-- AC-05 -->
公開済みで閲覧できるAPIの操作では、模擬実行を開くと、ステータスとメディア形式に対応する仕様の応答例を確認できる。更新系の操作も画面内で完結し、呼び出し件数は増えない。例や本文の定義がない場合は理由を表示する。

> 実装検証 test_openapi_key_console test_mock_responses_require_publication — 表示のみ：模擬応答、操作の公開条件、上流送信と実利用記録が0件であることを確認する。

<!-- AC-06 -->
閲覧できる公開商品から、公開版番号と操作を含むPython SDKを取得できる。利用者は接続先ポータル、環境、プロジェクト、短期Bearerを実行時に指定する。

> 実装検証 test_generated_product_client test_openapi_key_console — 表示のみ：公開仕様のダウンロード形式を検証し、生成物も同じ利用権判定を通ることを実測する。

<!-- AC-07 -->
承認済み操作の実行結果では、実際の送信開始から応答本文の読み取り完了までの所要時間をブラウザーで計測して表示する。認証情報の取得は計測に含めない。成功とHTTPの失敗は区別し、応答がない場合に所要時間を作らない。

> 実装検証 test_approved_api_measures_response_body — 表示のみ：許可やHTTP応答の判定は変えず、ブラウザーの時計と本文読取の遅延を含む表示を合成応答で検証し、応答がない場合は所要時間を表示しないことを照合する。
> 実装検証 test_approved_console_denial_replaces_previous_success — 表示のみ：承認済みクライアントで同じ操作を再実行し、合成の拒否を直前の成功とは区別して表示し、本文とリクエストIDが今回の応答に切り替わることを照合する。

### 受入テスト

- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_mock_responses_require_publication`
- 受入テスト `packages/backend/tests/test_product_sdk.py::test_generated_product_client`

- 受入テスト `tests/e2e/browser/test_api_docs.py::test_wrapped_history_label_keeps_action_rows` / `console-actions-wrapped.png`

- 受入テスト `tests/e2e/browser/test_busy_icon.py::test_busy_icon_follows_button_color` / `busy-primary-dark.png`

- 受入テスト `packages/frontend/tests/test_components.py::test_schema_block_preserves_json_tokens`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_schema_colors_and_native_copy` / `schema-light.png` / `schema-dark.png`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `specification.png` / `console-actions-desktop.png` / `console-actions-mobile.png`

- 受入テスト `tests/e2e/browser/test_exchange_error_guidance.py::test_api_docs_shows_exchange_error_description` / `exchange-mode-warning.png` / `exchange-token-warning.png` / `exchange-retry-success.png`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_oauth_exchange_form_accepts_only_documented_token_types`

- 受入テスト `packages/frontend/tests/test_required_product_trial.py::test_api_docs_runs_and_copies_curl`
- 受入テスト `tests/e2e/browser/test_approved_first_call.py::test_first_approved_call_reads_response_and_trace` / `first-use-prompt.png` / `first-use-response.png`
- 受入テスト `tests/e2e/browser/test_approved_response_time.py::test_approved_api_measures_response_body` / `response-time-ok.png` / `response-time-upstream-error.png`
- 受入テスト `tests/e2e/browser/test_approved_console_denial.py::test_approved_console_denial_replaces_previous_success` / `approved-console-denial-before.png` / `approved-console-denial-after.png`

- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `busy-hourglass.png`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `response.png` / `curl-copied.png`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_trial_uses_approved_environments_and_reuses_personal_credential`

## 却下した方針

画面での操作選択だけで認可を完了する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-02・AC-03・AC-04・AC-05・AC-06・AC-07 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-04 規則変更なし：仕様で選んだ操作から、承認済みのAPIクライアントへ移る入口を確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-22 規則変更なし：承認済みの商品仕様で操作を初めに閉じ、既存の画面操作試験では対象操作を明示的に展開する。実行権限・送信契約は変更しない。

- 2026-12-21 AC-02 規則変更なし：既存のブラウザー受入で公開仕様の入力例の反映、実行結果・リクエストIDの表示を3画面幅の明暗で照合する。
- 2026-12-17 AC-07 規則変更なし：承認済みクライアントで直前の成功表示が同じ操作への拒否応答に置き換わることを明暗・2幅で確認する。
- 2026-12-17 AC-07 呼び出し結果の表示に、ブラウザーから送信して本文を読み取るまでの所要時間を追加する。
- 2026-12-14 AC-02 規則変更なし：API仕様から実行を引き継ぐ共通の試験に、同じ入力を履歴から復元した場合の再実行と結果の照合を追加する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 AC-02 規則変更なし：業務デモの明暗配色で、API実行ボタンの処理中と無効を区別し、待機アイコンは操作ラベルと同じ色にする。
- 2026-12-11 AC-04 規則変更なし：交換の400応答の理由を画面で読み、失敗時に業務APIを呼ばないことと正常な応答での再試行を照合する。

- 2026-12-11 AC-01 規則変更なし：承認済みの商品を初めて呼び出し、商品専用の発行、短期認証による実行、表示した本文と照合IDを実ブラウザーで確認する。
- 2026-12-11 AC-03 規則変更なし：本文・応答・モデルを両テーマで読み、色の違い、ドラッグによる選択、ブラウザーがコピーしたJSONを照合する。
- 2026-11-25 OAuth交換に失敗した際の入力修正に必要な応答と、操作実行の受入テストを明記した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 APIカタログでスキーマの項目名と値を読み分けられるようにした。
- 2026-11-28 ライト・ダーク両方の配色に合わせるため、待機中の砂時計をボタンの文字と同じ色の線画に統一した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-11-29 待機表示を検証した #74 の各配色で、実測したボタンとアイコンの色および待機中の画像を追跡する。
- 2026-11-30 仕様から引き継いだ操作・環境と履歴からの入力復元をブラウザーで検証する。
- 2026-12-01 AC-02 規則変更なし：履歴保存の説明による実行ボタンの位置ずれを画面幅ごとに検出する。
- 2026-12-01 AC-02 定義のダウンロード形式をYAMLに統一し、登録済みの例を転記して呼び出す操作を検証する。
- 2026-12-02 共通の受入テストで、実行履歴から戻った際のお気に入り操作と商品リンクの間隔を確認する。
- 2026-12-02 AC-02 規則変更なし：実行後の操作を押し分けやすくし、コピー完了を見分けられるようにした。
- 2026-12-02 AC-02 規則変更なし：入力例を使うボタンとAPIを実行するボタンに異なる配色を割り当て、待機中も各操作の色を保つことを検査する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 操作列の折り返しを、分類配下に移したスタイルシートで確認する。
- 2026-12-05 AC-05 公開済みの応答例を実環境に送信せず確認できるようにした。
- 2026-12-05 公開商品の画面からPython SDKを取得し、公開版と操作を照合する。
- 2026-12-05 承認済みAPIと直接入力の切替、送信前の宛先と失効後の拒否を確認する。
- 2026-12-05 受入テスト「test_openapi_key_console」を更新し、商品詳細の利用状態と対象を表示し、承認済みの環境とプロジェクトをAPIクライアントに引き継ぐ。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
