# **利用者**は、**アクセスログ**を調べるとき、リクエストIDを指定して**問い合わせ**できる
<!-- REQ-012 -->

## 背景

同じAPIを繰り返し呼び出すと、操作名だけでは調査する呼び出しを特定できない。

## なぜ必要か

利用者と運営担当者が同じ呼び出しを確認するため。

## 決めた方針

<!-- AC-01 -->
アクセスログを20件ずつ表で表示する。行を選ぶと、その1件の開始・応答時刻、処理時間、結果、エラーコード、各識別子を確認できる。詳細表の全項目をページ全体のスクリーンショットに収められる。一覧に戻るリンクと、選んだ記録について質問・問い合わせを始めるボタンを表示する。詳細からチャットで記録について質問でき、問い合わせを送信するとリクエストIDを本文に含める。

> 実装検証 test_access_log_detail_and_support test_access_log_detail test_admin_pages_only_personal_logs test_dashboard_follows_selected_failure_to_personal_log test_chapter08_opens_empty_production_log_inquiry — ページングと、選んだリクエストIDが問い合わせに引き継がれることを画面で確認する。本人ログの問い合わせでは、同じ呼び出しの要約と確定後の受付番号を一緒に確認し、取消は送信せず確定だけを一度送信する。本番設定の合成ログを選ぶ場合に、同じ記録、運営宛、空欄の入力位置と未送信を確認する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_personal_log_pagination.py::test_admin_pages_only_personal_logs` / `personal-log-second-page-error.png` / `personal-log-inquiry.png`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_access_log_detail_and_support` / `log-detail.png`
- 受入テスト `packages/frontend/tests/test_required_people_logs.py::test_access_log_detail`
- 受入テスト `tests/e2e/browser/test_dashboard_logs_demo_scenes.py::test_dashboard_follows_selected_failure_to_personal_log` / `log-inquiry-context.png` / `log-inquiry-receipt.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_chapter08_production_inquiry.py::test_chapter08_opens_empty_production_log_inquiry` / `log-inquiry-empty.png` / `log-inquiry-empty-highlight.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

## 却下した方針

利用者が問い合わせのたびにリクエストIDを転記する方式は、取り違えが起きるため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_chapter08_opens_empty_production_log_inquiry、test_admin_pages_only_personal_logs、test_access_log_detail_and_support で、本人のログでリクエストIDと期間を直接指定し、詳細条件を取り消しても一覧に戻れることを確認する。
- 2026-12-28 AC-01 規則変更なし：test_access_log_detail_and_support で、利用者のアクセスログの2ページ目で、実際に開くリクエストIDを操作箇所として採取する。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：個人のログを調べるときも問い合わせとチャットへの入口を同じ位置に表示する。
- 2026-12-26 AC-01 規則変更なし：選んだ呼び出しと応答を並べ、同じリクエストIDを保って問い合わせに移れるようにした。

- 2026-12-23 AC-01 規則変更なし：本人ログから送信する前の空欄と503再送後に確定した受付番号・本文を同じログで確認する。

- 2026-12-22 AC-01 規則変更なし：本人ログの通常検索で固定したUTC期間を選ぶ。論理本番の合成502と同じID、運営宛、空欄のフォーカス、未送信を第8編17秒の幅と配色の組で照合する。

- 2026-12-22 AC-01 規則変更なし：本人ログのリクエストと問い合わせの現在地を同じIDで表示し、取得済みの商品・所属・環境を運営宛の送信前で確認する。本番設定の合成データで入力欄が空、送信が0件の状態を幅と配色の組で照合する。

- 2026-12-22 AC-01 規則変更なし：既存の本人ログから開く問い合わせで同じ呼び出しの要約・受付を合わせて表示する。同じID、取消時0件、確定時1件を幅と配色の組で照合する。

- 2026-12-18 AC-01 規則変更なし：管理者で本人アクセスログを開き、20件の次ページにあるエラーの時刻・IDを確認し、同じIDで問い合わせを開く。

- 2026-12-15 AC-01 規則変更なし：共有試験 test_access_log_detail_and_support で、詳細を開く前に390px幅で一覧を横に往復し、リクエストIDと見出しの対応や行順が変わらないことを確認する。詳細から問い合わせへのIDの引き継ぎは従来どおり検証する。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-01 規則変更なし：320px幅のヘッダーで操作の折返しを抑え、アクセスログの詳細・質問・問い合わせを従来どおり確認する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：アクセスログ一覧の表示面積を70％以上とする条件を保ち、変異検査で失敗した検査式を区別するため、test_access_log_detail_and_support の失敗メッセージに識別タグだけを追加した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-02 AC-01 規則変更なし：同じ記録の全項目と操作を画面全体で撮影できることを検証する。
- 2026-12-05 個人メニューの追加後も、1366・390・320px幅でアクセスログ表が画面高の70%以上を占めることを照合する。
