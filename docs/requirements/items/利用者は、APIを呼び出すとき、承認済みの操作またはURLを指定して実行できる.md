# **利用者**は、**API**を呼び出すとき、承認済みの操作または**URL**を指定して実行できる
<!-- REQ-007 -->

## 背景

利用申請を承認された後、利用者は対象のプロジェクトと環境でAPIの応答を確認する。接続先の**URL**が分かる場合は直接指定できる。

## なぜ必要か

OpenAPIの操作と本人の認証情報を使うことで、URLの組み立てやトークンの転記を省ける。

## 決めた方針

<!-- AC-01 -->
「APIクライアント」で承認済みの商品を選ぶと、その時点のOpenAPIから操作と入力欄を表示する。実行時にゲートウェイが本人・環境・操作の権限を確認する。URLを直接指定する場合はブラウザーから送信し、利用者が入力したヘッダーと、継手APIの呼び出しURLに限り明示的に選んだAPIキーを使う。

> Quint grants.scopeTest — 商品・利用環境・利用プロジェクトが異なる場合に転送を拒否する。

<!-- AC-03 -->
利用者と認証情報で許可された操作の共通部分だけを実行できる。

> Quint credentials.operationsTest — 利用者と認証情報で許可された操作の共通部分だけを実行できる。
> 実装検証 test_openapi_key_console — ブラウザーの直接送信時に使用するヘッダーとリダイレクトの扱いを確認する。

<!-- AC-02 -->
URL直接指定でキーを選んでいないときはポータルの資格情報を送信せず、リダイレクトを拒否する。応答のHTTPステータスと本文を表示する。

> 実装検証 test_manual_request_uses_only_entered_headers test_manual_url_displays_http_response — キー未選択で送信し、ステータスと本文の表示、ポータル認証の不送信、別URLに移らないことを確認する。

<!-- AC-04 -->
商品のAPI仕様で承認済みの操作にパス値を入力して「この操作をAPIクライアントで試す」を選ぶと、同じ利用者・商品・仕様の更新版・操作・利用環境・プロジェクトの場合に限り、同じパス値を承認済みAPIの入力欄に一時表示する。移動だけでは実行・履歴保存せず、認証情報・クエリ・本文を渡さない。別画面への移動、再読み込みまたはセッション終了で一時入力を破棄する。実行は利用者が明示し、承認と認証の既存規則を適用する。

> 実装検証 test_console_hands_off_path_without_sending test_console_path_draft_needs_explicit_current_transfer test_console_path_rejects_changed_subject_revision_and_scope test_console_path_navigation_cleans_only_its_own_pending_state test_console_path_loader_fails_closed_on_changed_navigation test_api_docs_transfers_only_path_values_to_current_approved_context — 表示のみ：既存の認可・送信・履歴保存を変更しない。合成の同じ公開仕様のSKU・利用先・操作を未送信のまま一時表示し、URLと履歴に値がなく、範囲が違えば表示しないことを確認する。明示した一回だけ既存処理で送信する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `console-oauth.png`
- 受入テスト `tests/e2e/browser/test_chapter07_console_path_handoff.py::test_console_hands_off_path_without_sending` / `console-path-handoff-before-send.png` / `approved-operation-before-expand.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_draft_needs_explicit_current_transfer`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_rejects_changed_subject_revision_and_scope`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_does_not_carry_empty_or_unversioned_input`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_navigation_cleans_only_its_own_pending_state`
- 受入テスト `packages/frontend/tests/test_console_path.py::test_console_path_loader_fails_closed_on_changed_navigation`
- 受入テスト `packages/frontend/tests/test_required_product_trial.py::test_api_docs_transfers_only_path_values_to_current_approved_context`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `console-url.png`
- 受入テスト `tests/e2e/browser/test_manual_http_response.py::test_manual_url_displays_http_response` / `manual-http-response.png` / `manual-http-redirect.png`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_request_uses_only_entered_headers`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`
- 受入テスト `packages/frontend/tests/test_required_product_views.py::test_console_shows_approved_operations_and_manual_url`

## 却下した方針

入力した任意のURLにポータルのトークンを自動送信すると、利用者の認証情報が別のサービスに渡ってしまう。

### 変更履歴

- 2026-12-28 AC-04 規則変更なし：test_console_hands_off_path_without_sending で、APIクライアントへ移動するボタンと移動後の未送信の入力を同じ試験から順に示す。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：APIクライアントで承認済みの操作、URLの直接指定、実行履歴を切り替える入口をそろえた。

- 2026-12-22 規則変更なし：承認済みの商品仕様で操作を初めに閉じ、既存の画面操作試験では対象操作を明示的に展開する。実行権限・送信契約は変更しない。

- 2026-12-23 AC-04 条件追加：API仕様とクライアントで同じパス値を入れ直さないよう一時引継ぎを追加する。既存の承認・認証・送信・履歴保存は変更しない。

- 2026-12-21 AC-01 規則変更なし：既存のブラウザー受入で直接入力と明示的な再実行の画面・実応答を3画面幅の明暗で照合する。
- 2026-12-14 AC-01 規則変更なし：承認済みの操作を履歴から復元し、明示して送信した一回だけ合成の接続先で受け取ることを検証する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-01 規則変更なし：承認済み商品を選ぶ操作と、ポータル呼び出しURLで明示的にキーを選ぶ操作を既存の実画面試験に結び付ける。
- 2026-12-23 AC-02 規則変更なし：URL直接入力の応答を組み立てる箇所に変異の対象を合わせる。HTTPステータスなどを残したまま本文だけを外すと、既存の受入試験で検出する。

- 2026-12-11 AC-02 規則変更なし：キーを選ばないURL直接入力を画面で操作し、応答本文とHTTPステータス、別URLへの案内を追わないことをガイドと照合する。
- 2026-12-08 操作指定の試験と同じ利用権モデルに転送前の取消競合を追加する。

- 2026-11-25 #34 の直接送信で使う資格情報の範囲を明記した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。

- 2026-11-28 URL直接指定でも本人が選択したAPIキーを利用できるようにした。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-11-30 仕様から引き継いだ操作・環境と履歴からの入力復元をブラウザーで検証する。
- 2026-12-01 共通の受入テストで、API詳細から呼び出す前に本文入力例・履歴保存・実行の配置を確認するようにした。
- 2026-12-01 定義の入力例からパス・クエリ・本文を転記した認証付きの呼び出しを確認する。
- 2026-12-02 共通の受入テストで、実行履歴から戻った際のお気に入り操作と商品リンクの間隔を確認する。
- 2026-12-02 共通の実行画面を使う受入テストで、curlコピーの完了表示と業務操作履歴ボタンとの間隔を確認する。
- 2026-12-05 規則変更なし：同じ受入テストで、実際の呼び出しに進む前に模擬応答と送信・利用記録が0件であることを照合した。
- 2026-12-05 公開商品の画面からPython SDKを取得し、公開版と操作を照合する。
- 2026-12-05 承認済みAPIと直接入力の切替、送信前の宛先と失効後の拒否を確認する。
- 2026-12-05 受入テスト「test_openapi_key_console」を更新し、商品詳細の利用状態と対象を表示し、承認済みの環境とプロジェクトをAPIクライアントに引き継ぐ。
- 2026-12-07 規則変更なし：test_grant_history、test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
