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

<!-- AC-02 -->
新しい確認画面では、担当リーダーが対象部署・プロジェクトの停止を確定するときに、空白を除き1〜500文字の停止理由を入力する。停止していない状態から停止に変わるときにだけ、その操作と同じトランザクションで専用の記録を残す。理由なしの既存クライアントは引き続き使え、その理由は未記録とし、過去分も補わない。取消・処理失敗・再開・同じ状態の指定では新たな停止理由を残さない。理由を表示するのは、対象と停止イベントの識別子が専用記録と一致するときだけとする。直近の停止イベントに理由がなければ以前の理由を表示しない。理由を取得できるのは管理者・監査担当と現在その対象を管理するリーダーに限る。通常の監査、通知、通常ログとエクスポートには理由を出さない。従来の停止と再開の権限・効果は変えない。

> Quint stopreasons.stopReasonTest — 停止への遷移だけが専用記録を増やし、現在の役割と担当に応じて専用読取に限り理由を返すことを照合する。
> 実装検証 test_limited_stop_reason test_stop_reasons_follow_confirmed_transitions test_stop_reason_is_never_in_standard_records test_stop_reason_legacy_events_do_not_reuse_older_text test_workspace_use_state — 停止確認の取消、理由の保存と未記録、対象別の限定取得および通常の記録への非露出を確認する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_stop_scope_preview.py::test_stop_scope_before_confirmation` / `org-before-stop-プロジェクト.png` / `org-before-stop-部署.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_stop_reasons.py::test_leader_stops_and_resumes_selected_project` / `project-before-stop.png` / `project-stop-confirmation.png` / `project-awaits-resume.png` / `project-resumed.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_workspace_console.py::test_workspace_key_console` / `stopped.png`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `packages/backend/tests/test_required_usage_settings.py::test_project_pause_and_resume_preserves_active_key`
- 受入テスト `tests/e2e/browser/test_stop_reasons.py::test_limited_stop_reason` / `department-stop-reason.png`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_is_never_in_standard_records`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_legacy_events_do_not_reuse_older_text`
- 受入テスト `packages/backend/tests/test_quint_stop_reasons.py::test_stop_reason_history`
- 受入テスト `packages/frontend/tests/test_required_people_workspace.py::test_workspace_use_state`
- 公開操作 `portal/change_state_api_workspace_units__key__state_put` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 公開操作 `portal/stop_reason_api_audit_stop_reason_get` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`

## 却下した方針

担当外の部署・プロジェクトまで変更する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：共通の test_workspace_key_console で、部署の詳細から［メンバーを追加］を開く直前の操作も採取する。所属や権限の検証内容は従来どおり。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：「アクセス制御」で停止する範囲と理由を確認してから確定する手順を照合する。
- 2026-12-26 AC-01 規則変更なし：test_leader_stops_and_resumes_selected_project の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 規則変更なし：対象に停止・再開を適用する際、個別の値公開設定の追加で停止理由と役割ごとの対象が変わらないことを test_stop_reasons_follow_confirmed_transitions で照合する。

- 2026-12-22 規則変更なし：共用の test_stop_scope_before_confirmation と test_limited_stop_reason を商品版の確認に追従させる。部署とプロジェクトの停止・再開の検証は変更しない。

- 2026-12-22 AC-01・02 規則変更なし：test_leader_stops_and_resumes_selected_project で担当プロジェクトの停止と理由保管を画面内で確認する。test_stop_scope_before_confirmation と test_limited_stop_reason は確認の変更に追従し、部署と商品版の範囲を維持する。

- 2026-12-22 AC-01・02 規則変更なし：test_leader_stops_and_resumes_selected_project で、担当プロジェクトの影響表示・確定停止・再開を3画面幅の明暗で照合し、別対象は変えず確定した停止にだけ理由を送ることを確認する。

- 2026-12-21 規則変更なし：既存受入テスト test_stop_scope_before_confirmation、test_workspace_key_console は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-21 AC-02 追加：確定した停止への遷移について理由を専用記録に保存し、現在の対象管理・監査資格に限り表示する。通常の監査と出力には理由を加えない。 停止時の入力・DB障害では例外の分類だけを診断に渡し、理由・原因オブジェクト・SQLパラメーターが通常ログへ出ないことを確認する。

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
