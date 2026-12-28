# **利用者**は、**アプリ認証**を発行するとき、**API操作**を限定できる
<!-- REQ-013 -->

## 背景

同じ利用者が目的の異なる複数のアプリを使うことがある。

## なぜ必要か

一つのアプリに業務上不要な操作を持たせないため。

## 決めた方針

<!-- AC-01 -->
発行者がアプリごとに利用者・API・操作を選ぶ。実行できるのは申請、利用者別の許可、認証情報の範囲に共通する操作に限る。

> Quint credentials.operationsTest — 利用者と認証情報の両方が許可した操作だけを実行する。
> 実装検証 test_person_operation_console test_client_tokens_reach_https — 発行時に選べる操作と転送時の権限を照合する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_credential_timeline.py::test_personal_app_demo_scope_before_issue` / `personal-app-operation-selection.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_operation_console.py::test_person_operation_console` / `delegate.png` / `app-scope.png` / `app-scope-mobile.png` / `app-revoked.png`
- 受入テスト `tests/e2e/aws/test_credential_tokens.py::test_client_tokens_reach_https`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`

## 却下した方針

アプリの設定で発行者本人の利用権を広げる方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：商品の「操作権限」ページから操作ごとの認証条件を確認する。
- 2026-12-26 AC-01 規則変更なし：アプリの対象と実行できる操作を見比べ、許可する操作だけを選べるようにした。

- 2026-12-23 規則変更なし：test_personal_app_demo_scope_before_issue は承認済みの環境を選び、発行前には送信せず、発行後は秘密を閉じた結果を照合する。

- 2026-12-23 AC-01 規則変更なし：test_personal_app_demo_scope_before_issue で、同一商品の5操作から一覧と商品別照会だけを選択する発行前の状態を、3画面幅の明暗で観測する。

- 2026-12-22 規則変更なし：許可された操作のみを明示的に開いて実行する。隔離HTTPS試験に合成在庫GETの受け口を追加しても、この操作別の許可範囲と拒否は変わらない。

- 2026-12-19 AC-01 規則変更なし：本人の個別設定を解除しても、アプリ認証の対象APIと操作の設定が変わらないことを既存の画面導線で確認する。

- 2026-12-14 AC-01 規則変更なし：test_person_operation_console で、390pxの縦並びから対象APIと許可操作を横移動なしで読むことを実測する。本人とアプリの許可、転送の可否と失効の判定は維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-01 規則変更なし：test_person_operation_console で本人とアプリの許可範囲を区別し、通常幅と390pxで設定済みの操作と失効前後の表示を確認する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-07 規則変更なし：test_person_operation_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-02 画面用Cookieを持たない外部アプリがクライアント認証で商品を呼び出し、利用権取消後に拒否されることを検証する。
- 2026-12-03 ブラウザーの初期読込を待ってから、画面の表示と操作範囲を検証する。
- 2026-12-04 受入テスト「person_operation_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「person_operation_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_person_operation_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
