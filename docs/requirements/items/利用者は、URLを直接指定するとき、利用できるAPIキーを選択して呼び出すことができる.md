# **利用者**は、**URL**を直接指定するとき、利用できる**APIキー**を選択して呼び出すことができる
<!-- REQ-010 -->

## 背景

APIクライアントの「URLを直接指定」で、利用者は接続先の認証用ヘッダーを手入力していた。

## なぜ必要か

発行済みのAPIキーを選んで呼び出せるようにし、秘密値の転記を省く。

## 決めた方針

<!-- AC-01 -->
利用者は本人の有効な個人キーや利用可能な共有キーを名前とプロジェクトで選べる。従来方式では本人のログイントークンとキーIDを使い、短期Bearer・アプリ・システム認証では選択した認証情報を短期トークンに交換する。送信時の利用権と失効状態はゲートウェイが検査する。

> 実装検証 test_manual_key_eligibility test_openapi_key_console test_chapter07_manual_production_stock_result — 本人が選べる候補と、キーの選択から応答・失効後の拒否までを確認する。

<!-- AC-02 -->
キーは初期状態では未選択とする。選択中は本人が開いているポータルの呼び出しURLにだけ認証を付ける。外部URLや手入力した認証ヘッダーとの重複は送信前に知らせる。

> 実装検証 test_manual_key_checks_destination_before_exchange — ブラウザーの送信先とヘッダーの検査を確認する。
> 実装検証 test_manual_key_warns_before_sending — 業務画面：初期状態を確認し、選択したキーでポータル外のURLや認証の重複を送信前に知らせ、入力を直すとポータルの応答を表示する。ローカルの合成データのみを使う。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_api_docs.py::test_chapter07_manual_production_stock_result` / `manual-stock-result.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_auth.py::test_browser_selected_legacy_key`

- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_key_eligibility`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_key_checks_destination_before_exchange`
- 受入テスト `packages/frontend/tests/test_api_client.py::test_manual_legacy_key_uses_id`
- 受入テスト `tests/e2e/browser/test_manual_key_choice.py::test_manual_key_warns_before_sending` / `manual-key-url-warning.png` / `manual-key-header-warning.png` / `manual-key-corrected-response.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_api_docs.py::test_openapi_key_console` / `console-url-key.png`

## 却下した方針

任意の外部URLへのポータル認証情報の送信。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：URLを直接指定する入力と応答を並べ、実行履歴からの復元でもキーの扱いを保つ。

- 2026-12-22 規則変更なし：承認済みの商品仕様で操作を初めに閉じ、既存の画面操作試験では対象操作を明示的に展開する。実行権限・送信契約は変更しない。 隔離された本番設定の応答IDとブラウザーの実測時間を表示し、失効拒否の転送なしを照合する。外部・不明のオリジンでは状態と本文だけを表示する。

- 2026-12-21 AC-01・AC-02 規則変更なし：既存のブラウザー受入で直接入力の初期未選択と発行済みキーの選択後の状態を3画面幅の明暗で照合する。
- 2026-12-17 AC-02 規則変更なし：test_manual_key_warns_before_sending で、未選択と送信前の案内、修正後の成功を幅390px・通常幅の明暗両方で照合する。

- 2026-12-14 AC-02 規則変更なし：共通のブラウザー試験で履歴から再実行した後、URL直接入力へ切り替えたときに送信せず、キーと応答を引き続き区別する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。

- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-11 AC-02 規則変更なし：キーを選んだ状態の入力確認、案内と修正後の応答を同じ実画面で照合する。

- 2026-11-28 認証ヘッダーの手入力を省けるよう、URL直接指定でのキー選択を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-30 仕様から引き継いだ操作・環境と履歴からの入力復元をブラウザーで検証する。
- 2026-12-01 共通の受入テストで、API詳細から呼び出す前に本文入力例・履歴保存・実行の配置を確認するようにした。
- 2026-12-01 共通の実行画面で入力例を転記して送信した場合の認証と応答を確認する。
- 2026-12-02 共通の受入テストで、実行履歴から戻った際のお気に入り操作と商品リンクの間隔を確認する。
- 2026-12-02 共通の実行画面を使う受入テストで、curlコピーの完了表示と業務操作履歴ボタンとの間隔を確認する。
- 2026-12-02 画面でキーIDを選択する場合の同一オリジンCookieと、外部利用の互換性を検証する。
- 2026-12-05 規則変更なし：同じ受入テストで、実際の呼び出しに進む前に模擬応答と送信・利用記録が0件であることを照合した。
- 2026-12-05 公開商品の画面からPython SDKを取得し、公開版と操作を照合する。
- 2026-12-05 承認済みAPIと直接入力の切替、送信前の宛先と失効後の拒否を確認する。
- 2026-12-05 受入テスト「test_openapi_key_console」を更新し、商品詳細の利用状態と対象を表示し、承認済みの環境とプロジェクトをAPIクライアントに引き継ぐ。
