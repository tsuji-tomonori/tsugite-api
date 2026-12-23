# **開発者**は、**配備**の資材を作るとき、固定した依存関係からLambdaの**レイヤー**を再生成できる
<!-- REQ-090 -->

## 背景

**レイヤー**を複数の関数が使う。

## なぜ必要か

関数コードと依存ライブラリの配備差分を判別するため。

## 決めた方針

<!-- AC-01 -->
ロックした依存関係からレイヤーを作る。同じ入力から再生成したZIPは同じハッシュになり、関数コードだけの変更では依存レイヤーは変わらない。

> 実装検証 test_layer_rebuild_is_reproducible test_backend_layer_changes_only_with_dependencies — 依存を固定して作ったレイヤーのZIP内容とハッシュを比較する。

<!-- AC-02 -->
Lambdaが使う依存宣言またはロック済みの依存が変わった場合、CIは各レイヤーのZIPに含まれるパッケージとバージョンを監査する。いずれかのレイヤーで指摘があれば検証は失敗する。

> 実装検証 test_lambda_dependency_changes_select_the_audit test_audits_all_packaged_lambda_dependencies — 開発工程：依存変更時の差分選択と、実配布物ごとの監査対象と成否を確認する。

<!-- AC-03 -->
配布用ワーカーと実行時依存レイヤーだけを読み込んで、同梱ガイドからマニュアルの回答を生成できる。

> 実装検証 test_agent_imports_from_worker_deployment_package — 開発工程：独立したPythonプロセスでワーカーの読み込み元、回答種別、ガイドの識別子を確認する。

### 受入テスト

- 受入テスト `tests/e2e/aws/test_model_packages.py::test_agent_imports_from_worker_deployment_package`

- 受入テスト `packages/tools/tests/test_ci_scope.py::test_lambda_dependency_changes_select_the_audit`
- 受入テスト `packages/tools/tests/test_required_delivery_operations.py::test_audits_all_packaged_lambda_dependencies`

- 受入テスト `packages/tools/tests/test_lambda_layer.py::test_layer_rebuild_is_reproducible`
- 受入テスト `packages/infra/tests/test_cdk_regression.py::test_backend_layer_changes_only_with_dependencies`

### 変更履歴

- 2026-12-08 ワーカーの配備パッケージ検査で、子プロセスの終了コードを明示的に照合して証跡に載せる。

- 2026-11-25 #17 の再現可能なレイヤー配布を受入条件にした。
- 2026-11-25 開発ツールとアーキテクチャテストをパッケージ構成に合わせて移設したため、受入テストの参照先を更新した。
- 2026-11-25 判定モデルも専用レイヤーで配布するため、用語にデータを含めた。

- 2026-11-26 方針ごとの検証先と観測する結果を明記した。
- 2026-11-28 Lambdaに配布する依存の更新を漏れなく監査するため、検査の対象と合格条件を明記した。
- 2026-11-29 要件と受入条件に固定の識別子を付け、用語の定義を共通化した。
- 2026-11-29 配布物だけでエージェントを起動できることを検証した 7cf805d3 の実行条件を反映した。
- 2026-11-29 ハンドラー別に分けたバックエンド配布物の変更と、共有Layerの変更を区別して検証するため、受入テストの配布物パスを更新した。
- 2026-12-03 共通ログのwheelから同じレイヤーを再生成でき、ワーカーがそのレイヤーからログを読み込むことを検証する。
- 2026-12-23 CDK共通試験に空の互換下限を入力しても、依存だけでレイヤーが変わる条件を引き続き検証する。
