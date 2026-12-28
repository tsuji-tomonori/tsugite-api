# **開発者**は、環境別の**利用権**を検証するとき、サンプル商品の**API**を呼び出すことができる
<!-- REQ-088 -->

## 背景

サンプルを含む構成では環境別の接続先から商品を試せる。

## なぜ必要か

承認された環境と商品を使い、実際の入力と応答を確認するため。

## 決めた方針

<!-- AC-01 -->
検証・準本番・本番の接続先で商品ごとのベースパスを指定する。[生成された商品仕様](../../../generated/sample-api/)の全商品が各5つの業務操作とGET /healthを提供する。公開用OpenAPIはFastAPIの定義と一致し、別商品の操作をその商品のパスでは呼び出せない。

> Quint grants.scopeTest — 商品・環境・プロジェクトが異なる呼び出しは転送しない。
> 実装検証 test_generated_product_contracts test_each_product_operation_through_lambda test_approved_calls_reach_upstream test_packaged_sample_products test_marketplace_contracts — 配布ZIPの全商品と代表6商品の承認後のHTTPS応答、実際のOpenAPI、環境別の接続先とLambdaの応答を照合する。

<!-- AC-02 -->
サンプルを含む配備では、ポータルが利用権を確認し、独立した提供元のHTTP APIをIAM署名付きで呼ぶ。環境別の登録済み接続先名と商品のベースパスを維持する。

> 実装検証 test_sample_gateway_bindings test_sample_gateway_signed_forwarding test_sample_gateway_environment_path — 開発工程：配備テンプレートと転送テストで2個のAPI ID、3環境の転送先、IAM署名と在庫の応答を照合する。

### 受入テスト

- 実装原本 `docs/examples/marketplace.json`

- 受入テスト `tests/e2e/aws/test_resources.py::test_packaged_sample_products`
- 受入テスト `tests/e2e/aws/test_portal.py::test_marketplace_contracts`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_sample_gateway_bindings`
- 受入テスト `packages/backend/tests/test_integrations.py::test_sample_gateway_signed_forwarding`
- 受入テスト `packages/sample_api/tests/test_stock_lambda.py::test_sample_gateway_environment_path`
- 配備後テスト `tests/e2e/deployed/test_origin_boundary.py::test_sample_gateway_requires_signature`

- 公開操作 `warehouse-stock/list_items_items_get` → `packages/sample_api/tests/test_stock_lambda.py::test_stock_response`
- 受入テスト `packages/sample_api/tests/test_stock_lambda.py::test_stock_response`

- 受入テスト `packages/sample_api/tests/test_products.py::test_generated_product_contracts`
- 受入テスト `packages/sample_api/tests/test_products.py::test_each_product_operation_through_lambda`
- 受入テスト `tests/e2e/aws/test_portal.py::test_approved_calls_reach_upstream`
- 受入テスト `packages/backend/tests/test_quint_grants.py::test_grant_history`

### 変更履歴

- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。
- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。
- 2026-12-08 既存のサンプルで転送前の利用権取消を扱うモデルを共有する。

- 2026-11-25 #27 の在庫サンプルを #58 の12商品・3環境の構成へ更新した。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-29 在庫一覧の実装が宣言した応答モデルを返すようにし、既存のLambda応答との互換性を照合した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 商品・プロジェクト・環境と取消履歴を独立して照合する。
- 2026-11-29 AC-01 規則変更なし：#76 で24商品になった後も残っていた旧件数を取り除いた。対象は生成した商品仕様の全件で、利用権の境界は同じ。
- 2026-11-29 商品台帳を変えた場合は、商品固有の操作と環境別検証の両方を照合する。
- 2026-11-29 AC-02 サンプルを実際の提供元HTTP APIとして試せるよう、ポータルとの分離と署名付き転送を検査する。
- 2026-11-29 提供元用Gatewayが署名なしの直接呼び出しを拒否することを本番配備後にも確認する。
- 2026-12-01 切り戻し対象のサンプル関数で、検証・準本番・本番それぞれのGatewayイベントを再生する。
- 2026-12-01 配備ZIPを実行した際の業務応答とJSONログを個別に読み取り、全商品の操作と追跡IDを照合する。
- 2026-12-01 利用権の拒否・許可を同一ログインのトレースIDで照合し、商品・環境・プロジェクトと、接続先のパラメータまたは例外情報を検査する。
- 2026-12-02 Cognitoの更新資格で開いた画面セッションを使い、既存の利用権と業務操作を検証する。
- 2026-12-03 各環境の商品APIが配布用ZIPと共通ログレイヤーで応答し、呼び出しのログを記録することを検証する。
- 2026-12-07 規則変更なし：test_grant_history が共有するQuint操作列の採取時に、生成元モデルと初期状態からの連番を検査する。
- 2026-12-23 CDK共通試験に空の互換下限を入力し、サンプル提供元の既存環境と入口の照合を維持する。
