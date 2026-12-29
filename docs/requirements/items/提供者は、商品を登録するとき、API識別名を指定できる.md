# **提供者**は、**商品**を登録するとき、**API識別名**を指定できる
<!-- REQ-054 -->

## 背景

<!-- 形式モデル recovery/specwrite.qnt -->

**API識別名**は、提供者が決める。

## なぜ必要か

利用者がURLから呼び出し対象を判断し、設定ファイルや手順書に記載できるようにする。

## 決めた方針

<!-- AC-01 -->
登録時に半角小文字の英字で始まる名前を指定する。数字とハイフンを含められ、全商品で一意とする。新規登録の入力中は形式の誤りを入力欄の近くに示し、商品名と識別名の表示例を更新する。登録済みの商品にも初回に限り設定でき、従来のUUID付きURLと承認済みの利用権はそのまま使える。

> Quint slug.reservedTest — 作成・改名・削除・再登録時の識別名の予約を検査する。
> 実装検証 test_api_slug_is_unique_and_fixed test_api_slug_openapi_matches_http test_existing_api_keeps_grants_when_named test_user_flow — 識別名の一意制約、使用文字、既存URLとの互換性をDB・HTTPで確認する。
> 実装検証 test_product_identifier_retry — 三つの幅の明暗で、提供一覧から新規登録を開き、欄直下で形式の修正理由を読み、識別名を訂正して他の入力を保つ。訂正時は作成を送らず、重複の拒否と同じ提供者での再ログインを経て下書きを一件だけ保存し、既存商品を変えないことを確認する。

### 受入テスト

- 受入テスト `packages/backend/tests/test_quint_governance.py::test_reserved_name_history`
- 受入テスト `packages/backend/tests/test_catalog.py::test_api_slug_is_unique_and_fixed`
- 受入テスト `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 公開操作 `portal/register` → `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 公開操作 `portal/edit_api_apis__key__put` → `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 公開操作 `portal/previewListingChange` → `packages/backend/tests/test_catalog.py::test_api_slug_openapi_matches_http`
- 受入テスト `packages/backend/tests/test_catalog.py::test_existing_api_keeps_grants_when_named`
- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `06-invoked.png`
- 受入テスト `tests/e2e/browser/test_product_identifier_retry.py::test_product_identifier_retry` / `identifier-format.png` / `duplicate-identifier.png` / `identifier-resumed.png` / `identifier-fixed.png`　必須条件 `mobile-light` `mobile-dark` `standard-light` `standard-dark` `wide-light` `wide-dark`

## 却下した方針

表示上の名称をURLに直接使うと、名称変更で呼び出し先が変わるため採用しない。

### 変更履歴

- 2026-12-29 AC-01 規則変更なし：test_user_flow の共通手順では、カタログを開いた直後の検索欄から対象商品を探す。
- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-26 AC-01 規則変更なし：識別名の形式を基本情報の入力中にも検査し、誤りを訂正しても他の段階の入力を保持する。

- 2026-12-23 規則変更なし：共通監査記録の拡張後も、登録・編集での商品識別名と同じ公開操作の契約を従来の実HTTPテストで照合する。

- 2026-12-23 AC-01 規則変更なし：共通試験で登録した識別名と同じ呼び出し URL を検査し、同じ在庫操作を掲載取下げ後にも選び直す。

- 2026-12-23 AC-01 規則変更なし：第10編の欄直下の形式エラーと訂正を、一覧から開いた既存の登録画面で390・1280・1440pxの明暗で照合する。未送信と他の入力の保持、重複拒否、再ログイン、下書きの再取得と既存商品の不変を続けて確認する。

- 2026-12-19 規則変更なし：共通の操作試験では、届いた利用申請で対象・段階・理由を確認してから承認する。要件の既存の判定と保存結果は変更しない。

- 2026-12-18 規則変更なし：共通の新規登録導線で、登録後の公開審査は確認を通して確定する。
- 2026-12-18 AC-01 規則変更なし：test_product_identifier_retry で、形式違反を保存前に欄で案内し、再ログイン後も入力した説明が残ることを確認する。
- 2026-12-18 AC-01 規則変更なし：重複と再ログイン後の訂正・保存を明暗と二つの幅で確認する。

- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。
- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。
- 2026-12-09 AC-01 規則変更なし：登録・編集の公開入力契約に既存のUUID衝突制約を反映し、HTTPと照合する。

- 2026-12-07 規則変更なし：test_user_flow でガイドの操作箇所と画面の採取を同じ描画状態にそろえ、実際の操作結果を確認する。

- 2026-11-30 同じ提供元・識別名の登録を再送したとき、DB確定前に書いた同じ仕様を再利用する。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 業務判定からHTTP応答への対応を実装再生で照合する。
- 2026-12-05 運用操作の対象・影響・理由を確定前に確認し、取消時は更新しないことを検証する。
- 2026-12-07 規則変更なし：test_reserved_name_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
