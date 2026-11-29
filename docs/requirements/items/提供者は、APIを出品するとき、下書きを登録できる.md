# **提供者**は、**API**を出品するとき、**下書き**を登録できる
<!-- REQ-040 -->

## 背景

**提供者**は、接続先と仕様を用意する。

## なぜ必要か

接続情報と操作仕様を確認してから社内に公開するため。

## 決めた方針

<!-- AC-01 -->
**API**を登録する。**下書き**には環境別の接続先と**OpenAPI**を保存する。

> Quint products.editTest — 文言変更と構造変更の後の公開状態・付与済みの権利を照合する。
> 実装検証 test_user_flow — 接続先の委任、保存されたOpenAPI、LambdaとHTTPSの転送内容を確認する。

<!-- AC-02 -->
提供チームは委任された環境別の接続先を選ぶ。Lambdaには呼び出し情報を渡し、HTTPSでは必要に応じてSecrets Managerの接続先用Bearerを使う。

> 実装検証 test_lambda_adapter test_https_adapter — 接続先の委任、保存されたOpenAPI、LambdaとHTTPSの転送内容を確認する。

### 受入テスト

- 受入テスト `tests/e2e/browser/test_portal.py::test_user_flow` / `draft.png`
- 受入テスト `packages/backend/tests/test_integrations.py::test_lambda_adapter`
- 受入テスト `packages/backend/tests/test_integrations.py::test_https_adapter`
- 受入テスト `packages/backend/tests/test_integrations.py::test_lambda_adapter`
- 受入テスト `packages/backend/tests/test_integrations.py::test_https_adapter`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_product_history`

## 却下した方針

入力途中の商品をカタログに掲載する方法は採用しない。

### 変更履歴

- 2026-11-25 53cf6ef で検証している環境別接続先の受入条件を追加した。

### 変更履歴

- 2026-11-25 53cf6ef の接続先別の転送条件を補った。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 公開申請の導入に合わせ、確認者と掲載条件を更新した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 申請中の改名で審査を閉じ、再申請後に公開できることを検査する。
