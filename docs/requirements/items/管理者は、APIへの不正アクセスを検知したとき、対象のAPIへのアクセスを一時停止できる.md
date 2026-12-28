# **管理者**は、**API**への不正アクセスを検知したとき、対象の**API**へのアクセスを一時停止できる
<!-- REQ-059 -->

## 背景

不正な呼び出しの疑いがある場合、個別の利用権取消だけでは対象API全体を保護できない。

## なぜ必要か

調査中に新たな呼び出しが接続先へ届くのを止めるため。

## 決めた方針

<!-- AC-01 -->
不正アクセスを検知し、対象APIに対する全アクセスを人の判断で一時停止できるようにする。

> Quint entitlement.stopTest — 有効な利用権でも停止・公開範囲外・キー失効時は拒否する。
> 実装検証 test_admin_stops_target_after_denial test_admin_confirms_exact_api_version_stop test_lifecycle test_stop_scope_before_confirmation — 管理者の一時停止後に既存の資格で転送が拒否されることを確認する。

<!-- AC-02 -->
新しい確認画面では、管理者が対象API版の停止を確定するときに、空白を除き1〜500文字の停止理由を入力する。停止していない状態から停止に変わるときにだけ、その操作と同じトランザクションで専用の記録を残す。理由なしの既存クライアントは引き続き使え、その理由は未記録とし、過去分も補わない。取消・処理失敗・再開・同じ状態の指定では新たな停止理由を残さない。理由を表示するのは、対象と停止イベントの識別子が専用記録と一致するときだけとする。直近の停止イベントに理由がなければ以前の理由を表示しない。理由を取得できるのは管理者・監査担当に限る。通常の監査、通知、通常ログとエクスポートには理由を出さない。従来の停止と再開の権限・効果は変えない。

> Quint stopreasons.stopReasonTest — 停止への遷移だけが専用記録を増やし、現在の役割と担当に応じて専用読取に限り理由を返すことを照合する。
> 実装検証 test_limited_stop_reason test_stop_reasons_follow_confirmed_transitions test_stop_reason_is_never_in_standard_records test_stop_reason_legacy_events_do_not_reuse_older_text test_suspension_controls_all_environments test_asset_stop_dialog_does_not_open_close_or_send_while_busy test_asset_stop_action_requires_reason_and_preserves_failure test_cancel_confirmation_leaves_publication_and_grants — 停止確認の取消、理由の保存と未記録、対象別の限定取得および通常の記録への非露出を確認する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_admin_api_stop_scene.py::test_admin_confirms_exact_api_version_stop` / `api-stop-confirmation.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_stop_scope_preview.py::test_stop_scope_before_confirmation` / `api-before-stop.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_admin_stops_target_after_denial` / `suspended.png`
- 受入テスト `packages/backend/tests/test_catalog.py::test_lifecycle`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`
- 受入テスト `tests/e2e/browser/test_stop_reasons.py::test_limited_stop_reason` / `api-stop-reason.png`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_is_never_in_standard_records`
- 受入テスト `packages/backend/tests/test_stop_reasons.py::test_stop_reason_legacy_events_do_not_reuse_older_text`
- 受入テスト `packages/backend/tests/test_quint_stop_reasons.py::test_stop_reason_history`
- 受入テスト `packages/frontend/tests/test_asset_stop_dialog.py::test_asset_stop_dialog_does_not_open_close_or_send_while_busy`
- 受入テスト `packages/frontend/tests/test_asset_stop_dialog.py::test_asset_stop_action_requires_reason_and_preserves_failure`
- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_suspension_controls_all_environments`
- 受入テスト `packages/frontend/tests/test_required_product_actions.py::test_cancel_confirmation_leaves_publication_and_grants`
- 公開操作 `portal/set_suspension` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`
- 公開操作 `portal/stop_reason_api_audit_stop_reason_get` → `packages/backend/tests/test_stop_reasons.py::test_stop_reasons_follow_confirmed_transitions`

## 却下した方針

検知後に通知するだけで人が停止できない運用は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：管理者が「アクセス制御」で停止する対象を確認し、拒否された後にやり直す手順を照合する。
- 2026-12-26 AC-01 規則変更なし：送信先の一覧と入力欄の選択が連動し、プロジェクトから全利用者に戻して一時停止を周知できることを確認する。

- 2026-12-23 規則変更なし：利用権のQuint再生で実モデルの環境指定なし認証情報を用い、従来の許可・拒否を同じ操作列で照合する。

- 2026-12-23 AC-02 規則変更なし：停止の確定だけでは通知を送らず、停止後に管理者が既存の全利用者向け通知を別途確定する一連の手順を照合する。

- 2026-12-23 AC-01 規則変更なし：合成の呼び出し拒否を監査の同じIDからたどって対象版を開く。停止確定後は同じ版の状態と、周知が送信を伴わない別画面への導線であることを6条件で確認する。

- 2026-12-22 AC-02 規則変更なし：test_asset_stop_dialog_does_not_open_close_or_send_while_busy と test_asset_stop_action_requires_reason_and_preserves_failure で、処理中の再操作・空の理由を拒み、通信失敗時は成功を表示せず、同じ対象への確定だけを送ることを確かめる。

- 2026-12-22 AC-01・02 規則変更なし：test_admin_confirms_exact_api_version_stop で対象と全環境への影響・理由・取消・確定を同じ画面で照合する。test_stop_scope_before_confirmation、test_limited_stop_reason、test_admin_stops_target_after_denial は確認操作の変更に追従し、既存の限定保存・監査と対象外の版を維持する。

- 2026-12-22 AC-01・02 規則変更なし：test_stop_scope_before_confirmation と test_limited_stop_reason の共用シナリオでプロジェクトの確認画面に追従する。商品版の停止前表示・取消・限定取得の検証は変更しない。

- 2026-12-21 規則変更なし：既存受入テスト test_stop_scope_before_confirmation、test_admin_stops_target_after_denial は停止の確定時に理由を入力し、これまでの検証対象と代表画像を維持する。

- 2026-12-21 AC-02 追加：確定した停止への遷移について理由を専用記録に保存し、現在の対象管理・監査資格に限り表示する。通常の監査と出力には理由を加えない。 停止時の入力・DB障害では例外の分類だけを診断に渡し、理由・原因オブジェクト・SQLパラメーターが通常ログへ出ないことを確認する。

- 2026-12-21 AC-01 規則変更なし：一時停止前に対象APIの全環境・全利用者への影響と、掲載変更・個別取消・通知送信ではないことを案内する。確認の取消では送信しないことを確かめる。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 停止・範囲外・キー失効が重なる場合の判定を検査する。
- 2026-12-02 監査履歴から対象APIを開くリンクをたどり、一時停止を検証する。
- 2026-12-03 Quintの利用権ケースを共通の呼び出し認可境界で再生し、従来の許可・拒否を照合する。
- 2026-12-05 確定ダイアログで選択された監査理由と、従来の操作経路を確認する。
- 2026-12-07 規則変更なし：test_entitlement_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
