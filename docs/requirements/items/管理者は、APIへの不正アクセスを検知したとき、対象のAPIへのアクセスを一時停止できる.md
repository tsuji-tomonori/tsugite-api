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
> 実装検証 test_admin_stops_target_after_denial test_lifecycle test_stop_scope_before_confirmation — 管理者の一時停止後に既存の資格で転送が拒否されることを確認する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_stop_scope_preview.py::test_stop_scope_before_confirmation` / `api-before-stop.png`　必須条件 `mobile-light` `mobile-dark` `wide-light` `wide-dark`
- 受入テスト `tests/e2e/browser/test_requirement_flows.py::test_admin_stops_target_after_denial` / `suspended.png`
- 受入テスト `packages/backend/tests/test_catalog.py::test_lifecycle`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_entitlement_policy`

## 却下した方針

検知後に通知するだけで人が停止できない運用は採用しない。

### 変更履歴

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
