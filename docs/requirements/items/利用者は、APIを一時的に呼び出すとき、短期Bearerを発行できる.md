# **利用者**は、**API**を一時的に呼び出すとき、**短期Bearer**を発行できる
<!-- REQ-006 -->

## 背景

**短期Bearer**は手動の検証にも使う。

## なぜ必要か

利用のたびに長期間有効な資格を配布せずに済むようにするため。

## 決めた方針

<!-- AC-01 -->
ポータルで有効期間と更新開始時刻を選ぶ。API Docsでも必要な時点で取得する。

> Quint credentials.lifetimeTest — 実行時点の最短の上限に達した瞬間から拒否する。
> 実装検証 test_credentials_console test_issue_use_and_retire_credentials — 発行画面で指定した更新時刻を実際のトークンの応答と照合する。
> 実装検証 test_credential_options_batch_approved_product_limits — 発行条件の取得で承認済み商品を増やし、商品別・全体の上限、閲覧範囲、DB照会数を照合する。
> 実装検証 test_project_with_no_approvals_can_see_empty_options — 未承認のプロジェクトに対し認証情報の候補と空の対象一覧を確認する。

### 受入テスト

- 受入テスト `packages/backend/tests/test_required_credentials.py::test_project_with_no_approvals_can_see_empty_options`
- 公開操作 `portal/options_api_credentials_options_get` → `packages/backend/tests/test_required_credentials.py::test_project_with_no_approvals_can_see_empty_options`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_credential_options_batch_approved_product_limits`
- 受入テスト `tests/e2e/browser/test_credentials_console.py::test_credentials_console` / `credentials.png`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`
- 受入テスト `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`　必須条件 `bearer-all` `bearer-project`
- 公開操作 `portal/issue_api_credentials_post` → `packages/backend/tests/test_required_credentials.py::test_issue_use_and_retire_credentials`

## 却下した方針

短期の呼び出し用に無期限のBearerを配る方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：発行前に短期Bearerの対象とトークンの時間軸を並べて確認できるようにした。

- 2026-12-23 規則変更なし：test_credentials_console は旧来の発行対象のまま、認証情報の秘密を明示操作で開閉する画面手順に合わせる。

- 2026-12-14 規則変更なし：共通の test_credentials_console で発行後の秘密を閉じ、390px幅でアプリの利用者・許可操作と有効期間を確認する。既存の発行・失効・認可の試験は維持する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-10 AC-01 規則変更なし：商品別と全体の有効期間上限を一括照会で算出し、承認済み商品が増えても照会回数と閲覧範囲を維持することを受入テストで確認する。

- 2026-12-09 規則変更なし：認証情報の選択肢を一括取得し、所属するプロジェクトによる絞り込みを照合する。

- 2026-12-07 規則変更なし：test_credentials_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-12-07 規則変更なし：共通試験test_credentials_consoleで秘密の表示が閉じたことを確認してから失効操作の画面例を取得する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 発行操作に対応する認証方式の条件別の実行結果を証跡に求める。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-02 APIキーの名称に統一した発行・失効操作で、従来と同じ利用条件・トークン更新を検証する。
- 2026-12-02 試験で利用者本人の照会の成功を待ってから、認証情報の発行・更新・失効を操作する。
- 2026-12-04 受入テスト「credentials_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 認証情報の発行を専用画面から行い、中止後の再入力と発行後の一覧表示を受入テストで確認する。
- 2026-12-05 受入テスト「credentials_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-27 AC-01 規則変更なし：未承認のプロジェクトに対し認証情報の候補と空の対象一覧を確認する。
