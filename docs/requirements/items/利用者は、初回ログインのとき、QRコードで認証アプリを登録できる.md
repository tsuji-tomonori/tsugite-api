# **利用者**は、**初回ログイン**のとき、QRコードで**認証アプリ**を登録できる
<!-- REQ-026 -->

## 背景

**初回ログイン**では、**認証アプリ**を登録して本人確認を行う。

## なぜ必要か

長い設定コードの転記ミスを減らし、スマートフォンだけで操作している場合も手入力で登録できるようにする。

## 決めた方針

<!-- AC-01 -->
認証アプリ登録画面を開くと、ポータルはブラウザー内で生成した登録用QRコードを表示する。設定コードとコピーボタンは閉じた状態とし、「設定コードを表示」を選ぶと確認・コピーできる。コピー完了時は文言の先頭にチェックマークを表示する。開閉しても入力中の6桁の確認コードを保持する。390×844pxの初期表示でQRコードと6桁の確認欄の両方を見られる。

> 実装検証 test_mfa_registration_codes test_registration_qr_matches_manual_code test_login_route_baseline — 表示のみ：既存のMFA登録手順に対し、QRの登録内容、画面での開閉・コピーと入力値の保持、狭幅でQRと確認欄が同時に見えることを観測し、撮影時はQR・登録情報を伏せる。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_portal.py::test_mfa_registration_codes` / `mfa-qr.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_ui_baseline.py::test_login_route_baseline` / `auth-setup-1440.png` / `auth-setup-390.png`
- 受入テスト `packages/frontend/tests/test_required_guide_home.py::test_registration_qr_matches_manual_code`

## 却下した方針

設定コードを最初から文字列で表示する方式。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-23 AC-01 規則変更なし：test_mfa_registration_codes で、同じ合成認証の登録手順を3画面幅の明暗で照合する。QR・設定コード・入力値は証跡に含めない。実AWSや実機の試験ではない。
- 2026-12-14 AC-01 規則変更なし：test_login_route_baseline で狭幅の同時表示を、test_mfa_registration_codes で撮影の登録情報マスクを明記し、QR・コピーの動作を保つ。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-11-28 QRコードでの初回登録と、同じ端末でも操作できる手動登録方法を追加した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-12-02 AC-01 規則変更なし：設定コードをコピーできたことをチェックマークでも確認する。
- 2026-12-02 MFA後に発行されたブラウザーCookieを含めて正規の本人照会を検証する。
