# **提供者**は、**API**を出品するとき、**下書き**を登録できる

## 背景

**提供者**（自チームのAPIを出品して利用条件を決める人）は、接続先と仕様を用意する。

## なぜ必要か

接続情報と操作仕様を確認してから社内に公開するため。

## 決めた方針

**API**（社内で呼び出せる業務機能のインターフェース）を登録する。**下書き**（提供プロジェクトと現在の公開審査者が確認できる公開前の掲載内容）には環境別の接続先と**OpenAPI**（HTTP APIの操作・入力・応答を記述する仕様）を保存する。

> Quint products.editTest — 文言変更と構造変更の後の公開状態・付与済みの権利を照合する。
> 実装検証 test_user_flow — 接続先の委任、保存されたOpenAPI、LambdaとHTTPSの転送内容を確認する。

提供チームは環境ごとに公開HTTPSまたはプライベートAPI GatewayのURLを指定するか、委任された接続先を選び、ベースパスを入力する。Lambdaには呼び出し情報を渡し、HTTPSでは必要に応じてSecrets Managerの接続先用Bearerを使う。

> Quint products.retargetTest — 接続先変更後の公開状態と付与済みの利用権を照合する。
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
- 2026-11-28 提供チームが出品時にURLとベースパスを指定できるようにした。
