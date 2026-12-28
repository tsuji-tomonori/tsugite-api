# **提供者**は、**利用者**の実行範囲を制限するとき、**API操作**を指定できる
<!-- REQ-048 -->

## 背景

同じAPIでも参照と更新で許可する利用者が異なる。

## なぜ必要か

商品単位の承認より細かく、利用者ごとの操作を制御するため。

## 決めた方針

<!-- AC-01 -->
提供者が利用者ごとにメソッドとパスを選ぶ。全解除で全操作を停止し、個別設定を解除すれば承認済みの範囲を継承する。

> Quint credentials.operationsTest — 利用者と認証情報の両方が許可した操作だけを実行する。
> 実装検証 test_person_operation_console test_subscriber_operation_policy_is_scoped_and_resettable — 全操作を外した状態と個別設定がなく承認範囲を継承する状態を、390px・通常幅の明暗の画面で再読込後も区別する。アプリの設定は変えない。

<!-- AC-02 -->
対象の商品版・提供環境・承認済み共有利用プロジェクト・本人の組み合わせで、既存の実効操作に追加制限を設定できる。追加制限は権限を増やさず、空の選択では対象に何も許可しない。解除後は既存の全体制限を保つ。二つの呼び出し経路で制限を同じように判定し、互換版を確認できるまでは新しい条件を保存しない。

> Quint scopedoperations.scopedOperationTest — 業務上の許可と観測を固定例の操作列で確認する。
> 実装検証 test_scoped_operation_formal_replay test_scoped_operation_rule_intersects_without_changing_shared_grants_or_keys test_scoped_operation_keeps_legacy_global_values_and_guards_writes test_scoped_operation_persisted_lifecycle test_provider_restricts_one_shared_project_operation — 指定した操作と既存の挙動を同じ合成データの正規APIで照合する。

### 受入テスト

- 受入テスト `packages/backend/tests/test_quint_scoped_operations.py::test_scoped_operation_formal_replay`
- 受入テスト `tests/e2e/browser/test_scoped_operation_policy.py::test_provider_restricts_one_shared_project_operation` / `scoped-project-selected.png` / `scoped-one-operation-removed.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_scoped_operation_keeps_legacy_global_values_and_guards_writes`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_scoped_operation_persisted_lifecycle`
- 受入テスト `tests/e2e/browser/test_operation_console.py::test_person_operation_console` / `selected.png` / `individual-zero-390-light.png` / `approval-inherited-390-light.png` / `individual-zero-390-dark.png` / `approval-inherited-390-dark.png` / `individual-zero-1440-light.png` / `approval-inherited-1440-light.png` / `individual-zero-1440-dark.png` / `approval-inherited-1440-dark.png`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable`
- 受入テスト `packages/backend/tests/test_operation_policy.py::test_scoped_operation_rule_intersects_without_changing_shared_grants_or_keys`
- 公開操作 `portal/set_operations_api_apis__key__operation_policy_put` → `packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable`
- 公開操作 `portal/get_operations_api_apis__key__operation_policy_get` → `packages/backend/tests/test_operation_policy.py::test_subscriber_operation_policy_is_scoped_and_resettable`
- 受入テスト `packages/backend/tests/test_quint_policy.py::test_operation_policy`

## 却下した方針

本人を識別できない共有キーで個別の制限を回避する方法は採用しない。

### 変更履歴

- 2026-12-28 AC-01・AC-02 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-27 AC-01 規則変更なし：対象商品の「操作権限」で個人とプロジェクトの操作制限を設定する手順を確認する。
- 2026-12-26 AC-01 規則変更なし：test_person_operation_console の共通手順で左ナビの「すべてのメニュー」から対象画面を開き、同じ業務操作と結果を確認する。

- 2026-12-23 規則変更なし：承認済みの同じ商品の本番共有利用先2件を並べ、本人の3操作のうち1操作を外して保存しても、ほかの2操作と別共有利用先が使えることを実行して確認する。

- 2026-12-23 AC-02 規則変更なし：承認済みの同じ対象に対する操作の登録・参照・変更・解除を、実HTTPと確定した範囲別操作の行で照合する。

- 2026-12-23 AC-02：対象の商品版・提供環境・承認済み共有利用プロジェクト・本人の組み合わせで、既存の実効操作に追加制限を設定できる。追加制限は権限を増やさず、空の選択では対象に何も許可しない。解除後は既存の全体制限を保つ。二つの呼び出し経路で制限を同じように判定し、互換版を確認できるまでは新しい条件を保存しない。

- 2026-12-22 規則変更なし：許可された操作のみを明示的に開いて実行する。隔離HTTPS試験に合成在庫GETの受け口を追加しても、この操作別の許可範囲と拒否は変わらない。

- 2026-12-19 AC-01 規則変更なし：個別設定が0件の状態と承認範囲の継承を、390px・通常幅の明暗で再読込後も区別する。個別設定の解除で認証情報側の設定は変えない。

- 2026-12-14 AC-01 規則変更なし：test_person_operation_console で、提供者の操作指定と本人の権限を照合する既存試験を維持し、390pxではアプリの設定を横移動なしで確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-13 AC-01 規則変更なし：test_person_operation_console で本人の操作権限をすべて外した後も、アプリの設定は一覧で別に確認できることを検証する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-09 規則変更なし：名簿の取得方法を共通化し、利用者別の操作範囲を照合する。

- 2026-12-07 規則変更なし：test_person_operation_console でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 シークレット更新後に旧世代による再試行が拒否されることを検査する。
- 2026-12-03 権限判定をCedarの共通境界に移し、この要件の公開操作と受入結果を照合する。
- 2026-12-03 ブラウザーの初期読込を待ってから、画面の表示と操作範囲を検証する。
- 2026-12-04 受入テスト「person_operation_console」で、マニュアルに掲載する操作時点の画面を撮影する。
- 2026-12-05 受入テスト「person_operation_console」を更新し、画面例は閲覧用HTMLとして確認する。
- 2026-12-05 test_person_operation_console の開始画面・操作先を更新し、従来の業務結果も照合する。
- 2026-12-07 規則変更なし：test_operation_policy が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
