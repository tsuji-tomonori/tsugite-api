# **利用者**は、自分の**API**呼び出しを調べるとき、本人の**アクセスログ**を確認できる
<!-- REQ-039 -->

## 背景

同じプロジェクトの複数の人が同じ商品を呼び出す。

## なぜ必要か

本人が失敗した呼び出しを特定できるようにするため。

## 決めた方針

<!-- AC-01 -->
「アクセスログ」の一覧・詳細・ダウンロードはログインした本人の呼び出しに限定する。管理者がこの画面を開いた場合も本人の範囲を適用する。

> Quint audit.personalLogTest — 本人画面は管理権限があっても本人の記録だけを返す。
> 実装検証 test_access_log_scopes test_access_log_detail_and_support test_admin_pages_only_personal_logs — 本人スコープが一覧・詳細・ダウンロードすべてに効くことを確認する。

### 受入テスト

- 受入テスト `packages/frontend/tests/test_access_log_detail.py::test_direct_personal_log_detail_uses_approved_labels`
- 受入テスト `tests/e2e/browser/test_personal_log_pagination.py::test_admin_pages_only_personal_logs` / `personal-log-first-page.png`
- 受入テスト `packages/backend/tests/test_org_access.py::test_access_log_scopes`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_access_log_detail_and_support` / `log-list.png`
- 受入テスト `packages/backend/tests/test_quint_governance.py::test_log_history`

### 変更履歴

- 2026-12-26 AC-01 規則変更なし：本人のログ詳細を直接開く場合も、許可された同じ所属と商品の表示名だけを使用する。

- 2026-12-18 AC-01 規則変更なし：管理者で本人アクセスログを開き、20件の次ページにあるエラーの時刻・IDを確認し、同じIDで問い合わせを開く。

- 2026-12-15 AC-01 規則変更なし：共有試験 test_access_log_detail_and_support で、本人のアクセスログを390px幅で横に移動しても、ページ全体は横に動かず、各列と本人のリクエストIDが対応することを確認する。閲覧範囲やダウンロードの条件は変更しない。
- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 AC-01 規則変更なし：本人用アクセスログの検索条件・一覧の表示を狭い端末と背の低いウィンドウで確認する。閲覧範囲の判定は変更しない。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：アクセスログ一覧の表示面積を70％以上とする条件を保ち、変異検査で失敗した検査式を区別するため、test_access_log_detail_and_support の失敗メッセージに識別タグだけを追加した。

- 2026-11-25 #39・#46 で分かれた本人用と監査用の閲覧範囲を利用者側からも追跡できるようにした。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 権限の異なる閲覧者が続けて監査ログを照会する場合を検査する。
- 2026-12-02 本人のログ詳細の全項目と相談の操作を狭い画面でも確認する。
- 2026-12-05 個人メニューの追加後も、1366・390・320px幅でアクセスログ表が画面高の70%以上を占めることを照合する。
- 2026-12-07 規則変更なし：test_log_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
