# **リーダー**は、担当する**部署**や**プロジェクト**の利用を制御するとき、**API**の利用を停止または再開できる
<!-- REQ-004 -->

## 背景

組織やプロジェクトを単位に利用を一時停止する必要がある。

## なぜ必要か

対象組織に属する利用をまとめて制御し、必要な時点で再開するため。

## 決めた方針

<!-- AC-01 -->
担当部署・プロジェクトに対して停止・再開できるようにする。

> Quint entitlement.stopTest — 有効な利用権でも停止・公開範囲外・キー失効時は拒否する。
> 実装検証 test_workspace_key_console test_project_pause_and_resume_preserves_active_key test_stop_scope_before_confirmation — 担当範囲の停止・再開を実際の所属と照合する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_stop_scope_preview.py::test_stop_scope_before_confirmation` / `org-before-stop-プロジェクト.png` / `org-before-stop-部署.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `stopped.png`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_required_usage_settings.py::test_project_pause_and_resume_preserves_active_key`

## 却下した方針

担当外の部署・プロジェクトまで変更する方法は採用しない。

### 変更履歴

- 2026-12-21 AC-01 規則変更なし：部署とプロジェクトの利用設定で停止前に呼び出しの影響範囲を示し、確認を取り消すと対象も別組織も変更しないことを確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-12 規則変更なし：幅390pxで保存ボタンの最小高さ48pxと左内側余白24pxを照合する条件を保ち、変異検査でどちらが失敗したかを区別するため、test_workspace_key_console の失敗メッセージに識別タグだけを追加した。

- 2026-12-07 規則変更なし：test_workspace_key_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-12-02 組織の管理者・リーダーの受入試験では発行済みの旧キーを用意し、統合した一覧で所有者と範囲を確認する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-04 受入テスト「workspace_key_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「workspace_key_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_workspace_key_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
