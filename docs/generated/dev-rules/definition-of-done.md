Warning: truncated output (original token count: 77984)
Total output lines: 1322

# 開発完了の定義

## マージ前

`main` 向けの必須チェック `test` は、最新のPR本文による要件検査と同じ先端コミットのVerify成功を確認します。
差分で選んだ変異の検出結果は `mutation-組番号` の `層名.log` に保存します。対象検査の失敗・中断・未実行は未完了です。

## マージ後

同じ統合コミットの [デプロイと本番E2E](../../../.github/workflows/deploy.yml) が実際に成功し、[証跡の保存](../../../.github/workflows/evidence.yml) で対応する Source-merge を確認した時点で完了です。
本番E2Eが失敗した場合は起票されたIssueから実行記録を確認します。復旧は対象マージのrevert PRを同じ検証・配備経路で反映します。

## 全体の行カバレッジ

単体・結合テストとブラウザーE2Eの計測を合算します。分野別の数値は内訳です。合否には対象ブランチの有効なGitHubルールを使います。

| 判定項目 | 基準・対象 |
| --- | --- |
| 単体テストのパッケージ別下限 | C0 90%、C1 85% |
| 全体の最低行カバレッジ・許容低下幅 | 各PRの `definition-of-done` 成果物に適用値を掲載 |
| 計測対象 | `packages/api-auth/src`、`packages/backend/src/app`、`packages/logging/src/tsugite_logging`、`packages/database`、`packages/frontend/src/web_app`、`packages/infra`、`packages/sample_api/src/sample_api`、`packages/agent/src`、`packages/model/src`、`packages/tools` |
| 計測から除くパターン | `*/tests/*`、`*/cdk.out/*`、`*/__pycache__/*` |

## 分野別の変更と必要な検査

実在するファイルを1つ変更した場合の例です。複数のファイルを変更すると対象が広がります。過去の計測で変更行を通ったスイートも再実行の対象になります。

| 分野 | 変更ファイルの例 | 合格が必要なテスト | 追加の検査・生成 |
| --- | --- | --- | --- |
| 共通ログ | `packages/logging/src/tsugite_logging/record.py` | 共通ログ、API呼び出し認証、サンプルAPI、エージェント、推論モデル、アーキテクチャ、バックエンド、フロントエンド、インフラ、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| API呼び出し認証 | `packages/api-auth/src/api_auth/authorizer.py` | API呼び出し認証、アーキテクチャ、バックエンド、インフラ、開発ツール | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| サンプルAPI | `packages/sample_api/src/sample_api/apis/bundle_recipes.py` | サンプルAPI、アーキテクチャ、バックエンド、インフラ、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| エージェント | `packages/agent/src/chat_retrieval.py` | エージェント、アーキテクチャ、バックエンド、インフラ、ブラウザーE2E | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| 推論モデル | `packages/model/src/completion.py` | 推論モデル、アーキテクチャ、インフラ | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| バックエンド | `packages/backend/src/app/apis/consumer/access_logs.py` | API呼び出し認証、エージェント、アーキテクチャ、バックエンド、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| フロントエンド | `packages/frontend/src/web_app/actions/activity.py` | アーキテクチャ、フロントエンド、ブラウザーE2E | Ruff（書式・静的解析）、型検査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| インフラ | `packages/infra/app.py` | アーキテクチャ、インフラ | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| データベース | `packages/database/migrations/env.py` | API呼び出し認証、エージェント、アーキテクチャ、バックエンド、データベース、ブラウザーE2E、開発ツール | Ruff（書式・静的解析）、型検査、API設計書・契約の生成、CDK合成・インフラ文書生成、AWSエミュレーターE2E |
| 開発ツール | `packages/tools/ci/audit_infra.py` | アーキテクチャ | Ruff（書式・静的解析）、型検査、依存関係・CDK監査、CDK合成・インフラ文書生成 |

## CIの検査項目と実行条件

条件欄の `steps.scope.outputs` は、PRの差分からCIが決めた実行計画です。各行のリンクは判定を実行するステップを指します。

| 検査 | 確認内容 | 実行条件 |
| --- | --- | --- |
| [ファイルの配置を検査](../../../.github/workflows/check.yml#L38) | Git管理下の全ファイルについて、ディレクトリの用途、拡張子、配布禁止資材を検査する。 | すべてのPR |
| [Pythonコードの必要性を検査](../../../.github/workflows/check.yml#L41) | PRで孤立したローカル関数を検出し、間接利用があり得る定義をレビューに示す。 | すべてのPR |
| [文書と生成元の対応を検査](../../../.github/workflows/check.yml#L47) | 文書の生成元・リンク・起動手順・配備環境の設定一覧が掲載版と一致する。 | すべてのPR |
| [完了の定義の掲載版を検査](../../../.github/workflows/check.yml#L50) | 完了の定義の掲載版がワークフロー、検査設定、テスト定義と一致する。 | すべてのPR |
| [完了の定義を生成](../../../.github/workflows/check.yml#L56) | 分野別のテスト定義と有効なカバレッジ基準から完了の定義を生成できる。 | すべてのPR |
| [受入テストから要件原本の更新漏れを検査](../../../.github/workflows/check.yml#L68) | 全E2Eから要件を逆引きし、変更された受入テストの参照元に変更理由がある。 | すべてのPR |
| [要件別の受入テスト定義を検査](../../../.github/workflows/check.yml#L73) | 各要件に実在する受入テストと証跡の取得方法が定義されている。 | すべてのPR |
| [要件の方針とQuintモデルのPR差分を照合](../../../.github/workflows/check.yml#L135) | 変更した方針について、対応するQuint宣言の差分または実装検証の理由を確認する。 | すべてのPR |
| [要件とQuintの操作列を照合](../../../.github/workflows/check.yml#L140) | 全形式モデルの不変条件を検査し、日本語の一覧と操作列を再生成して差分を調べ、操作列を単体・結合テストで再生する。 | すべてのPR |
| [テーブル差分と形式仕様の差分を照合](../../../.github/workflows/check.yml#L188) | 変更したテーブルとその形式仕様が同じ変更提案で更新されている。 | すべてのPR |
| [テーブルごとの不変条件をTLCで検証](../../../.github/workflows/check.yml#L193) | 各テーブルの有限モデルの全到達状態で不変条件が成立する。 | すべてのPR |
| [SQLiteとPostgreSQLで移行と戻しを再生](../../../.github/workflows/check.yml#L196) | 全移行版について実データを入れ、進める・戻す・再び進める操作とカラム契約を検証する。 | すべてのPR |
| [受入操作の索引利用を検査](../../../.github/workflows/check.yml#L201) | API操作の実行計画から未審査の走査・使われない索引・キーの重複を検出する。 | すべてのPR |
| [大量の監査履歴と呼び出し履歴で検索性能を検証](../../../.github/workflows/check.yml#L215) | 実際の検索を2,000万件のPostgreSQLで実行し、索引利用・件数・P95応答時間を検証する。 | `steps.scale.outputs.required == 'true'` |
| [アプリのCRUDとテーブル要件を照合](../../../.github/workflows/check.yml#L221) | 要件の受入操作で読み書きされたテーブルを、コミット後の観測結果と形式仕様で照合する。 | すべてのPR |
| [障害時の不変条件と実装の回復結果を照合](../../../.github/workflows/check.yml#L226) | 競合・期限・部分保存・応答消失・旧版との互換性を実際の故障順序で検証する。 | すべてのPR |
| [uv run --locked --all-packages pytest --collect-only -q tests/e2e/deployed](../../../.github/workflows/check.yml#L255) | 本番用E2Eを認証情報なしで収集できる。 | すべてのPR |
| [設計書のファイル名と内容を照合](../../../.github/workflows/check.yml#L257) | API・DB設計書、商品仕様、暗号技術台帳を空のディレクトリに再生成し、掲載版と照合する。 | すべてのPR |
| [公開操作と受入テストの対応を検査](../../../.github/workflows/check.yml#L260) | 変更した公開操作ごとに、同じ要件に登録した受入テストを照合する。 | すべてのPR |
| [バックエンドと商品APIのHTTP契約を検証](../../../.github/workflows/check.yml#L265) | 操作ごとに公開仕様の全ステータスを観測し、実応答の本文を検査する。 | すべてのPR |
| [IBM ValidatorとRedoclyで全公開仕様を検査](../../../.github/workflows/check.yml#L268) | IBMのREST設計規則と共通エラーのOpenAPI規約を満たす。 | すべてのPR |
| [パッケージの単体テストを実行](../../../.github/workflows/check.yml#L298) | 対象パッケージのテストを独立したジョブで実行し、JUnitとカバレッジを記録する。 | `needs.plan.outputs.packages != '[]'` |
| [テスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L309) | 生のテスト証跡にも認証値を残さない。 | `needs.plan.outputs.packages != '[]'` かつ `${{ !cancelled() }}` |
| [task types](../../../.github/workflows/check.yml#L339) | 各配布単位と開発ツールのPyright・mypy型検査が成功する。 | `needs.plan.outputs.types == 'true'` |
| [uv run --locked --all-packages python -m packages.tools.ci.ci_browser_shards --count 2 --index "$SHARD"](../../../.github/workflows/check.yml#L361) | ブラウザーの操作結果と画面証跡を記録する。 | `contains(fromJSON(needs.plan.outputs.suites), 'tests/e2e/browser')` |
| [テスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L365) | 生のテスト証跡にも認証値を残さない。 | `contains(fromJSON(needs.plan.outputs.suites), 'tests/e2e/browser')` かつ `${{ !cancelled() }}` |
| [task test:aws](../../../.github/workflows/check.yml#L411) | AWS上の連携をエミュレーターで検証する。 | `needs.plan.outputs.aws == 'true'` かつ `needs.plan.outputs.aws_portal_only != 'true'` |
| [task test:aws -- -k test_cognito_browser](../../../.github/workflows/check.yml#L414) | 画面だけの変更ではCognitoとの連携を確認する。 | `needs.plan.outputs.aws == 'true'` かつ `needs.plan.outputs.aws_portal_only == 'true'` |
| [テスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L417) | 生のテスト証跡にも認証値を残さない。 | `needs.plan.outputs.aws == 'true'` かつ `${{ !cancelled() }}` |
| [uv run --locked --all-packages python -m packages.tools.ci.ci_browser_shards --count 2 --merge "$RUNNER_TEMP/verify-browser"](../../../.github/workflows/check.yml#L479) | 同じコミットの全ブラウザー分割を照合し、JUnit・分岐計測と画面証跡を欠落なく合算する。 | `${{ !cancelled() }}` かつ `needs.browser.result == 'success'` |
| [python3 tests/formal/input_labels.py --browser-report artifacts/tests-e2e-browser.xml](../../../.github/workflows/check.yml#L482) | 編集画面の必須記号と保存時のブラウザー検査が省略されていないことを確認する。 | `${{ !cancelled() }}` かつ `needs.browser.result == 'success'` |
| [python3 -m tests.architecture.frontend.test_guide_coverage artifacts/tests-e2e-browser.xml](../../../.github/workflows/check.yml#L485) | 全記事の各手順に対応する実操作と記事閲覧の成功を照合する。 | `${{ !cancelled() }}` かつ `needs.browser.result == 'success'` |
| [Markdown文書の表題を検証](../../../.github/workflows/check.yml#L503) | 文書の最初のレベル1見出しに日本語がある。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.documents == 'true'` |
| [変更ファイルの文字コードと改行を検査](../../../.github/workflows/check.yml#L507) | 変更したテキストはUTF-8（BOMなし）・LFで、末尾の改行が1つある。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.full != 'true'` |
| [task lint](../../../.github/workflows/check.yml#L523) | 全体のRuff書式検査・静的解析と、Git管理対象のテキスト検査が通る。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.full == 'true'` |
| [変更したPythonファイルの書式と静的検査](../../../.github/workflows/check.yml#L526) | 追加・変更したPythonファイルにRuffの書式違反やルール違反がない。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.lint == 'true' && steps.scope.outputs.full != 'true'` |
| [task test:hooks](../../../.github/workflows/check.yml#L535) | Gitフックが機密情報を含むコミットや保護対象ブランチへの不正なプッシュを拒否する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.hooks == 'true'` |
| [task synth](../../../.github/workflows/check.yml#L546) | 配布物をビルドし、CDKからCloudFormationテンプレートを合成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [同じロックから再ビルドしたLambda LayerのSHA-256を照合](../../../.github/workflows/check.yml#L552) | 依存ロックまたはビルダーの変更時は、再生成したLambda依存パッケージのSHA-256が一致する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [uv run --locked --all-packages python packages/tools/packaging/build_frontend.py](../../../.github/workflows/check.yml#L563) | フロントエンドの配布物を生成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.frontend_build == 'true'` |
| [インフラ設計書を生成](../../../.github/workflows/check.yml#L579) | 合成済みテンプレートのNameタグとAWS仕様から、各リソースの用途、設定項目・定義・設定値の表、タグ表を生成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [インフラ設計書の混入と手編集を検査](../../../.github/workflows/check.yml#L586) | インフラ設計書を変更したときは、全ファイルが今回の生成結果か公開済みの同一スナップショットに一致する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [生成した設計書を証跡に含める](../../../.github/workflows/check.yml#L599) | マージ後に公開するインフラ設計書を証跡と一緒に保存できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.synth == 'true'` |
| [task contracts docs:api docs:crypto test -z "$(git status --porcelain -- docs/generated/logging.md)" ](../../../.github/workflows/check.yml#L605) | OpenAPI・テーブル定義・API設計書・運用ログ定義書・暗号技術台帳を生成できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.design == 'true'` |
| [画面仕様書の生成と差分検査](../../../.github/workflows/check.yml#L610) | 画面定義・閲覧権限・操作例から再生成した画面仕様書が掲載版と一致する。 | `${{ !cancelled() }}` |
| [商品別OpenAPIの生成と差分検査](../../../.github/workflows/check.yml#L616) | 商品別のOpenAPI YAMLをFastAPIから再生成し、コミット済みの仕様と一致する。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.design == 'true'` |
| [task audit](../../../.github/workflows/check.yml#L622) | CDKの監査結果を出力し、Lambda実行時依存に対するpip-auditが通る。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.audit == 'true'` |
| [対象テストを実行し、全体カバレッジを集計](../../../.github/workflows/check.yml#L625) | 差分に応じて選ばれたテストが成功し、比較元の計測結果と合わせて全体を集計できる。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.suites != '[]'` |
| [パッケージごとの単体テストカバレッジを検査](../../../.github/workflows/check.yml#L632) | パッケージ別に単体テストのみで行・分岐の両方が設定した下限を満たす。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.suites != '[]'` |
| [行カバレッジをブランチルールと照合](../../../.github/workflows/check.yml#L636) | 全体の行カバレッジが、対象ブランチの下限と許容低下幅を満たす。 | `${{ !cancelled() }}` かつ `steps.scope.outputs.coverage == 'true'` |
| [カバレッジと成果物へのリンクをCIの概要に表示](../../../.github/workflows/check.yml#L654) | 行カバレッジとXML成果物へのリンクをCIの概要で確認できる。 | `${{ !cancelled() }}` かつ `steps.coverage_artifact.outcome == 'success'` |
| [今回のJUnit・画面証跡から要件別の合否を判定](../../../.github/workflows/check.yml#L663) | 今回の実行対象となった要件について、JUnit結果と指定された証跡から合否を判定できる。 | `${{ !cancelled() }}` かつ `${{ !cancelled() }}` |
| [NumPy更新前後の日本語検索を比較](../../../.github/workflows/check.yml#L673) | 同じ日本語入力と固定した実モデルでNumPy更新前後の埋め込み、検索順位、キャッシュを照合する。 | `${{ !cancelled() }}` |
| [アップロード前に証跡の認証情報をマスク](../../../.github/workflows/check.yml#L699) | 要件別証跡に認証値を残さず、処理できた成果物だけをアップロードする。 | `${{ !cancelled() }}` かつ `${{ !cancelled() && hashFiles('evidence/report.md') != '' }}` |
| [集約したテスト成果物の認証情報をマスク](../../../.github/workflows/check.yml#L716) | 集約JUnit・観測ログをマスクしてから、HTML/PDFを生成する。 | `${{ !cancelled() }}` かつ `${{ !cancelled() }}` |
| [Build screenshot report](../../../.github/workflows/check.yml#L724) | JUnit結果とスクリーンショットからレポートを生成できる。 | `${{ !cancelled() }}` かつ `${{ !cancelled() && steps.mask_test_artifacts.outcome == 'success' && steps.scope.outputs.report == 'true' && hashFiles('artifacts/junit.xml') != '' }}` |
| [検証計画と並列ジョブの結果を確認](../../../.github/workflows/check.yml#L739) | 差分判定、選択したパッケージの単体テスト、テーブルとHTTPの契約検査がすべて成功する。 | `${{ !cancelled() }}` かつ `${{ !cancelled() }}` |
| [JavaScriptの命名規則を検査](../../../.github/workflows/check.yml#L771) | JavaScriptの関数名とクラス名を構文木で検査し、ドメイン用語を照合する。 | `${{ !cancelled() }}` |

### 静的解析の設定

| ツール | ルール・対象 |
| --- | --- |
| Ruff | `E4`、`E7`、`E9`、`F`、`I`、`B006`、`B009`、`B010`、`B012`、`B014`、`B015`、`B016`、`B018`、`B020`、`B026`、`B032`、`B904`、`S307`、`S501`、`S502`、`S602`、`S701`、`UP`、`F631`、`PT011`、`PT012` |
| Pyright | `packages/logging/src`、`packages/infra/src`、`packages/tools/ci`、`packages/tools/demo`、`packages/tools/design`、`packages/tools/operations`、`packages/tools/packaging`、`packages/tools/testing`、`packages/sample_api/src`、`packages/api-auth/src`、`packages/agent`、`packages/model`、`packages/backend/src/app`、`packages/database/src/tsugite_db` |
| Pyright（strict） | `packages/database/src/tsugite_db/models`、`packages/backend/src/app/schemas/catalog`、`packages/backend/src/app/schemas/base.py` |
| インフラ・開発ツール・商品APIのmypy | `packages/infra/src`、`packages/tools/ci`、`packages/tools/demo`、`packages/tools/design`、`packages/tools/operations`、`packages/tools/packaging`、`packages/tools/testing`、`packages/sample_api/src` |
| mypy（strict=True） | `packages/database/src/tsugite_db/models`、`packages/backend/src/app/schemas/catalog`、`packages/backend/src/app/schemas/base.py` |
| フロントエンドのmypy（strict=True） | `packages/frontend/src/web_app`、`packages/frontend/tests` |

## テストが確認する条件と期待結果

分野ごとにテスト関数を1行ずつ掲載します。条件別の確認内容はテストに付けた日本語の説明から取得します。

### 共通ログ（6項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 許可した識別子・数値・日付だけを記録し、秘密値と自由入力をマスクする。 | — | [test_identity_and_parameter_privacy](../../../packages/logging/tests/test_logging.py#L13) |
| 実行中だけセッションと別名を付与し、例外時にも出力先と利用者情報を戻す。 | — | [test_invocation_restores_handlers_and_context](../../../packages/logging/tests/test_logging.py#L47) |
| ブラウザー・API・モデルが同じ重要度、操作指示、安全な画面名と識別子を使う。 | — | [test_shared_record_levels_and_identifiers](../../../packages/logging/tests/test_logging.py#L102) |
| 必須項目の欠落、未知の項目、型や列挙値の違反を出力前に拒否する。 | — | [test_writer_rejects_invalid_records](../../../packages/logging/tests/test_logging.py#L117) |
| コンソールへ書く前にブラウザー用の必須項目・値域・追加項目を検証する。 | — | [test_browser_writer_validates_output](../../../packages/logging/tests/test_logging.py#L138) |
| ライブラリの重大度を共通の四段階に収め、自由記述や引数を出力しない。 | — | [test_dependency_levels](../../../packages/logging/tests/test_logging.py#L154) |

### API呼び出し認証（8項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 呼び出し元と操作を検査した後に利用者とプロジェクトをAPI Gatewayへ返す。 | — | [test_allow_operation](../../../packages/api-auth/tests/test_authorizer.py#L10) |
| 入口の秘密値、認証方式、パスのいずれかが不正ならDBに接続せず拒否する。 | — | [test_reject_invalid_event_before_database](../../../packages/api-auth/tests/test_authorizer.py#L20) |
| 認証情報の拒否と認証サービスの障害を区別してログに記録する。 | — | [test_identity_errors](../../../packages/api-auth/tests/test_authorizer.py#L34) |
| 操作が拒否されたときは監査イベントとアクセスログを同じ要求IDで保存する。 | — | [test_denied_operation_is_audited](../../../packages/api-auth/tests/test_authorizer.py#L42) |
| 商品を特定できない障害は原因をログに残し、商品にひも付く監査行は作らない。 | — | [test_asset_lookup_errors](../../../packages/api-auth/tests/test_authorizer.py#L54) |
| 操作パスのない許可済み要求は商品単位の判定結果を返す。 | — | [test_invocation_without_operation](../../../packages/api-auth/tests/test_authorizer.py#L67) |
| 予期しない障害は種類を記録し、Lambdaの失敗として呼び出し元に返す。 | — | [test_unexpected_error_is_reported](../../../packages/api-auth/tests/test_authorizer.py#L74) |
| 拒否記録の保存が失敗した場合はDB例外と要求IDを保ったまま通知する。 | — | [test_denial_audit_failure_reports_storage_error](../../../packages/api-auth/tests/test_diagnostics.py#L8) |

### サンプルAPI（11項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 正常と該当なしでは障害通知を出さず、DB障害では実際の500の本文を記録する。 | — | [test_sample_error_log](../../../packages/sample_api/tests/test_error_logs.py#L13) |
| ポータルの実行ロールから呼び出す場合だけセッションを引き継ぎ、商品と操作を識別できる。 | — | [test_sample_trusts_only_portal_role](../../../packages/sample_api/tests/test_error_logs.py#L41) |
| 掲載中の商品の各操作で、正常・入力不正・該当なし・DB障害の実応答を公開仕様と照合する。 | — | [test_product_http_contract](../../../packages/sample_api/tests/test_http_contract.py#L25) |
| 既定値のない必須クエリでは入力例を捏造せず、未指定時の422を公開仕様に残す。 | — | [test_required_query_has_no_fabricated_example](../../../packages/sample_api/tests/test_http_contract.py#L66) |
| 全商品の出品仕様がFastAPIと一致し、再生成した各YAMLを同じ内容で公開できる。 | — | [test_generated_product_contracts](../../../packages/sample_api/tests/test_products.py#L14) |
| 全商品で5つの業務操作とヘルスチェックを実行し、商品境界とLambda応答を照合する。 | — | [test_each_product_operation_through_lambda](../../../packages/sample_api/tests/test_products.py#L32) |
| 共通ヘルスチェックを除く操作と詳細レスポンスの項目で、全サンプル商品を区別できる。 | — | [test_catalog_business_operations_are_distinct](../../../packages/sample_api/tests/test_products.py#L75) |
| 不良数の上限をゼロにすると、無欠点の検品ロットだけを取得できる。 | — | [test_inspection_defect_threshold_includes_zero](../../../packages/sample_api/tests/test_products.py#L93) |
| 環境名だけの接続確認には転送先を示さず、本文なしの成功を返す。 | 検証環境の登録URLを確認する<br>準本番環境の登録URLを確認する<br>本番環境の登録URLを確認する<br>登録した末尾スラッシュなしのURLを使う<br>末尾スラッシュ付きでも直接応答する | [test_sample_publication_probe](../../../packages/sample_api/tests/test_publication_probe.py#L26) |
| 在庫サンプルが操作に応じたステータスとJSON応答を返す。 | 登録されている商品の在庫一覧を返す<br>指定した商品の在庫を返す<br>未登録の商品は該当なしと返す | [test_stock_response](../../../packages/sample_api/tests/test_stock_lambda.py#L36) |
| Gatewayから届いた環境付きの商品パスで在庫の詳細を取得する。 | 検証環境の接頭辞を外して転送する<br>準本番環境の接頭辞を外して転送する<br>本番環境の接頭辞を外して転送する | [test_sample_gateway_environment_path](../../../packages/sample_api/tests/test_stock_lambda.py#L61) |

### エージェント（7項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 生成クエリだけに一致する商品は意味検索の候補から外す。 | — | [test_rewritten_similarity_needs_support_from_original_question](../../../packages/agent/tests/test_agent_retrieval.py#L6) |
| 手順という語を含む商品探しでも、モデルが選んだ検索先と検索語で根拠を取得する。 | — | [test_model_can_choose_catalog_for_question_with_manual_keyword](../../../packages/agent/tests/test_agent_retrieval.py#L18) |
| 推論が使えないときも、明示的な依頼だけを対象にして確認できた出典を選ぶ。 | — | [test_agent_routes_explicit_requests_without_models](../../../packages/agent/tests/test_agent_retrieval.py#L42) |
| 最初の検索先に根拠がないときだけ別の検索先を試し、モデルが選んだ資料と手順を返す。 | — | [test_agent_tries_other_permitted_source_when_first_has_no_evidence](../../../packages/agent/tests/test_agent_retrieval.py#L66) |
| 検索先に質問を裏付ける候補がない場合は候補なしを返す。 | — | [test_agent_returns_empty_after_evidence_is_exhausted](../../../packages/agent/tests/test_agent_retrieval.py#L91) |
| 対象外の埋め込みが優勢なときは商品を示す語があっても検索しない。 | — | [test_outside_model_score_stops_before_any_search](../../../packages/agent/tests/test_agent_retrieval.py#L97) |
| 埋め込みの件数が合わない場合は不完全なクエリや文書を候補に入れない。 | — | [test_semantic_disregards_incomplete_model_batches](../../../packages/agent/tests/test_agent_retrieval.py#L113) |

### 推論モデル（18項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 重複する入力の埋め込みを再利用し、空のバッチは推論前に拒否する。 | — | [test_embedding_reuses_vectors_and_validates_batch](../../../packages/model/tests/test_model_workers.py#L32) |
| 検索モデルへの選択肢を許可された操作に限定し、候補が空ならモデルを呼び出さない。 | — | [test_completion_limits_tool_choices](../../../packages/model/tests/test_model_workers.py#L53) |
| モデルのハッシュが異なる場合は一時ファイルを破棄し、正しいモデルを取得した後は再利用する。 | — | [test_model_download_verifies_digest_before_reuse](../../../packages/model/tests/test_model_workers.py#L66) |
| 起動済みの生成モデルを再利用し、提示した資料の範囲と決定的な生成条件を渡す。 | — | [test_generation_returns_grounded_result_from_warm_process](../../../packages/model/tests/test_model_workers.py#L85) |
| 応答しない生成プロセスを停止し、同じモデルをCPUで再起動して準備完了を待つ。 | — | [test_model_process_recovers_from_failed_health_check](../../../packages/model/tests/test_model_workers.py#L108) |
| 埋め込みモデルと長さ制限付きトークナイザーを初回だけ読み込む。 | — | [test_embedding_load_reuses_cpu_model_and_tokenizer](../../../packages/model/tests/test_model_workers.py#L128) |
| 成功時は戻り値を保ち、重みの検証エラーは診断ログを出して呼び出し元へ伝える。 | — | [test_model_runtime_logs_failures_and_preserves_exceptions](../../../packages/model/tests/test_model_workers.py#L151) |
| 起動中に終了したプロセスと応答期限を超えたプロセスを区別して後片付けする。 | — | [test_completion_startup_handles_crash_and_timeout](../../../packages/model/tests/test_model_workers.py#L172) |
| 同じ観測結果は合格し、許容値を超えた数値や検索・キャッシュの差があると失敗する。 | 許容値を超える成分差<br>候補との類似度の変化<br>検索結果の入れ替わり<br>推論バッチの呼び出し差<br>追い出し後の再計算の差 | [test_numpy_comparison_detects_regression](../../../packages/model/tests/test_numpy_compatibility.py#L18) |
| 重複する文章は一度だけ推論し、ウォーム実行でも入力順に対応する埋め込みを返す。 | — | [test_embedding_worker_reuses_each_text_and_preserves_batch_order](../../../packages/model/tests/test_required_model.py#L43) |
| 各モデルは質問をデータとして送り、温度・シードと出力形式を固定して同じ構造の応答を返す。 | 検索語モデルの選択肢をカタログと手順の検索に限定する<br>回答モデルの見出しと出典番号を渡された候補だけに限定する | [test_generation_workers_request_reproducible_schema_constrained_output](../../../packages/model/tests/test_required_model.py#L85) |
| 業務更新だけが指定されて検索先が残らなければ、モデルを起動せず空の選択を返す。 | — | [test_no_permitted_search_target_skips_inference](../../../packages/model/tests/test_required_model.py#L116) |
| 推論サービスの出力が壊れたJSONなら検索先や検索語を作らず、選択なしとして返す。 | — | [test_broken_json_does_not_return_invented_search_action](../../../packages/model/tests/test_required_model.py#L126) |
| 生成サーバーに接続できなければ呼び出し失敗を通知し、エラーログに質問本文を含めない。 | — | [test_unavailable_inference_server_reports_failure_without_disclosing_question](../../../packages/model/tests/test_required_model.py#L137) |
| 多数の異なる質問が続いた後でも直近の埋め込みを再利用し、古い質問は正しく再計算する。 | — | [test_warm_embedding_cache_keeps_recent_queries_and_recomputes_old_texts](../../../packages/model/tests/test_required_model.py#L154) |
| ONNXが埋め込みの代わりに異なる型を返した場合は、検索に使えるベクトルとして返さない。 | — | [test_non_dense_onnx_output_fails_the_embedding_request](../../../packages/model/tests/test_required_model.py#L172) |
| 判定は専用レイヤーの重みとトークナイザーを使い、二度目には同じ推論セッションを再利用する。 | — | [test_decision_worker_loads_weights_and_tokenizer_from_layer](../../../packages/model/tests/test_required_model.py#L196) |
| 生成用の固定版の重みを一度取得し、メモリキャッシュを作り直した後も一時ファイルを再利用する。 | 検索語生成用の固定版の重みを再利用する<br>回答生成用の固定版の重みを再利用する | [test_generation_worker_reuses_downloaded_versioned_weights](../../../packages/model/tests/test_required_model.py#L234) |

### アーキテクチャ（123項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| 検索の判断処理を単独で配布し、ジョブの永続化をバックエンドに限定する。 | — | [test_agent_publishes_flat_worker_modules](../../../tests/architecture/agent/test_distribution.py#L8) |
| CDKのAccess関数に指定したモジュールと関数が認証パッケージの配布対象にある。 | — | [test_authorizer_handler_belongs_to_api_auth](../../../tests/architecture/api-auth/test_entrypoint.py#L9) |
| 試行から到達するSQL・AWS操作を読み取りに制限し、実操作と同じ判定を必須にする。 | — | [test_previews_use_read_only_decisions](../../../tests/architecture/backend/test_preflight.py#L6) |
| 公開操作のOpenAPI IDと実装が対応する | — | [test_published_operations_have_stable_ids](../../../tests/architecture/backend/test_routes.py#L6) |
| FastAPIに登録した業務ルートはapis配下で定義し、下位層からルーターを参照しない。 | — | [test_route_handlers_belong_to_api_layer](../../../tests/architecture/backend/test_routes.py#L18) |
| デモを含む全操作で、公開するパス・クエリの各項目に記録またはマスクの方針がある。 | — | [test_parameters_have_logging_policy](../../../tests/architecture/backend/test_session_logs.py#L8) |
| 登録された再利用ワークフロー・アクションとサンプルが、実行入口から参照されることを確かめる。 | — | [test_local_actions_and_samples_have_consumers](../../../tests/architecture/core/test_asset_reachability.py#L77) |
| 孤立した循環参照と呼出先の削除を検出し、イベントを持つ入口から到達する連鎖を認める。 | — | [test_reusable_workflows_require_reachable_callers](../../../tests/architecture/core/test_asset_reachability.py#L117) |
| 単なる文字列・出力専用・別の一時ファイルをサンプルの利用実績に含めない。 | — | [test_sample_references_require_real_input_operations](../../../tests/architecture/core/test_asset_reachability.py#L133) |
| Git追跡下の全非Python資材を入口と参照からたどり、孤立物とモデル中間物を拒否する。 | — | [test_all_non_python_files_have_consumers](../../../tests/architecture/core/test_asset_reachability.py#L279) |
| 参照のない資材と相互参照だけの孤立群を拒否し、Pythonから読む資材だけを認める。 | — | [test_unreferenced_and_cyclic_resources_are_rejected](../../../tests/architecture/core/test_asset_reachability.py#L295) |
| 形式ケースJSONを拒否し、ワークフロー・静的入口・ロックファイルを必要資材として認める。 | — | [test_model_intermediates_are_rejected_and_tool_inputs_remain](../../../tests/architecture/core/test_asset_reachability.py#L316) |
| 全層の単体テスト・アーキテクチャテスト・E2Eに簡潔な日本語の説明がある。 | — | [test_test_cases_have_japanese_descriptions](../../../tests/architecture/core/test_case_descriptions.py#L20) |
| 各パッケージの依存宣言から逆依存をたどり、変更元と利用側の単体テストを選ぶ。 | — | [test_workspace_dependency_changes_verify_consumers](../../../tests/architecture/core/test_ci_scope.py#L17) |
| 実装が他の配布単位から読み込むモジュールを解析し、変更時に利用側のテストが選ばれる。 | — | [test_imported_modules_verify_their_actual_consumers](../../../tests/architecture/core/test_ci_scope.py#L45) |
| PR説明・CSS・各層のテスト変更で、キャッシュがなくても無関係な層やCDKを起動しない。 | — | [test_verify_skips_unrelated_packages_even_without_coverage](../../../tests/architecture/core/test_ci_scope.py#L68) |
| AWSエミュレーターは合成済みテンプレートを使い、モデル定義の変更はCDKの単体テストでも検証する。 | — | [test_emulator_and_model_manifest_verify_deployment_inputs](../../../tests/architecture/core/test_ci_scope.py#L84) |
| Verifyが差分判定の出力を使い、対象外のCDK合成・AWS・ブラウザー・単体テストを起動しない。 | — | [test_workflow_runs_expensive_steps_only_for_selected_outputs](../../../tests/architecture/core/test_ci_scope.py#L97) |
| HTTP契約検査の失敗・中断・未実行では集約を失敗にし、すべて合格したときだけ成功する。 | — | [test_http_contract_failure_blocks_the_aggregate_job](../../../tests/architecture/core/test_ci_scope.py#L128) |
| CIは単体テストの計測後にパッケージ別の行・分岐カバレッジを必須判定する。 | — | [test_verify_enforces_package_unit_coverage](../../../tests/architecture/core/test_ci_scope.py#L158) |
| 本文編集、定期検証、デプロイで対応するコミットの検査と証跡を必要とする。 | — | [test_release_policy_workflows](../../../tests/architecture/core/test_ci_scope.py#L173) |
| ブラウザー分割を同じ先端で実行し、全組の合算後に必須項目と要件別証跡を判定する。 | — | [test_browser_shards_are_required_before_acceptance](../../../tests/architecture/core/test_ci_scope.py#L207) |
| コンパイルキャッシュの有無によらず合成・AWS検証を実行し、バックエンド単体を独立ジョブで一度だけ実行する。 | — | [test_native_cache_and_backend_parallelism_keep_required_checks](../../../tests/architecture/core/test_ci_scope.py#L233) |
| 全実装のインポートを調べ、配布単位を越える未許可の依存を検出する。 | — | [test_runtime_dependencies_respect_layer_boundaries](../../../tests/architecture/core/test_dependencies.py#L7) |
| エージェント・推論・画面・入力スキーマから責務外の通信や永続化に依存すると検出する。 | — | [test_io_adapters_stay_in_their_layer](../../../tests/architecture/core/test_dependencies.py#L20) |
| 起動タスクや配備環境の入力を変更すると、掲載版の再生成が必要になる。 | — | [test_published_entrypoints_match_sources](../../../tests/architecture/core/test_document_sources.py#L28) |
| 要件原本と執筆用の指示を除き、公開文書には生成元と索引が必要である。 | — | [test_documents_have_sources](../../../tests/architecture/core/test_document_sources.py#L34) |
| 執筆用のリンク・実行コマンドの参照先が存在し、要件のひな形を読み込める。 | — | [test_authoring_links_and_template](../../../tests/architecture/core/test_document_sources.py#L52) |
| 要件・設計書・生成文書・各層の説明書は、日本語を含む表題で目的を示す。 | — | [test_markdown_documents_have_japanese_titles](../../../tests/architecture/core/test_documents.py#L27) |
| 全要件の固定ID・要件文・必須の節・共通語彙を索引生成と同じ規則で検査する。 | — | [test_requirements_follow_the_project_vocabulary](../../../tests/architecture/core/test_documents.py#L40) |
| 各方針から実在する受入テストや再生ケースを参照し、モデルの全ケースを使用する。 | — | [test_formal_requirement_coverage](../../../tests/architecture/core/test_formal_contracts.py#L21) |
| Verifyが一覧と操作列を再生成し、モデル検査・実装再生と証跡の保存を毎回実行する。 | — | [test_verify_runs_models_and_replays](../../../tests/architecture/core/test_formal_contracts.py#L100) |
| 実装の関数・クラスは共通英語名を使い、テストと型定義を含む全宣言が命名規則に従う。 | — | [test_python_identifiers_follow_vocabulary](../../../tests/architecture/core/test_identifiers.py#L50) |
| 非同期関数・入れ子クラス・複数形・複合語を検査し、無関係な部分一致を除く。 | — | [test_identifier_rules_detect_nested_and_async_declarations](../../../tests/architecture/core/test_identifiers.py#L66) |
| JavaScriptの宣言名もPython正本の旧表記を検出し、無関係な部分一致を除く。 | — | [test_javascript_identifier_rules_use_python_vocabulary](../../../tests/architecture/core/test_identifiers.py#L82) |
| Gitに登録する通常ファイルの配置と拡張子を照合し、配布先へのテストや作業用資材の混入を検出する。 | — | [test_repository_file_layout](../../../tests/architecture/core/test_layout.py#L79) |
| 正規の配布物や検証資材を許可し、同じファイルを別の用途の場所に置いた場合は拒否する。 | — | [test_layout_rejects_misplaced_files](../../../tests/architecture/core/test_layout.py#L91) |
| 全パッケージがuvワークスペースに属し、単体テストと固有のアーキテクチャテストを持つ。 | — | [test_packages_have_collected_tests_and_metadata](../../../tests/architecture/core/test_packages.py#L10) |
| 全パッケージに適用する行と分岐の下限、およびuvの既定のPyPI取得先を確認する。 | — | [test_workspace_coverage_and_index](../../../tests/architecture/core/test_packages.py#L38) |
| Pythonの実装と型定義の冒頭に、役割を示す日本語のモジュール説明が一つだけある。 | — | [test_python_files_start_with_japanese_purpose](../../../tests/architecture/core/test_packages.py#L50) |
| どの単体テストでも定数だけのassertや同一式同士の等価比較を検出する。 | — | [test_unit_assertions_check_observations](../../../tests/architecture/core/test_packages.py#L61) |
| 入口のない相互再帰を検出し、コールバック・公開関数・登録済みの入口を保つ。 | — | [test_local_cycles_and_registered_functions](../../../tests/architecture/core/test_python_usage.py#L9) |
| 名前空間への動的アクセスとテスト専用の参照は要レビューにとどめる。 | — | [test_dynamic_and_test_only_findings](../../../tests/architecture/core/test_python_usage.py#L30) |
| 別モジュール間の孤立した循環を検出し、同名関数の別名利用を正しい所有元に結ぶ。 | — | [test_private_imports_respect_owner_and_reachability](../../../tests/architecture/core/test_python_usage.py#L48) |
| Git差分から追加と最後の参照削除を検出し、既存警告の行移動を無視する。 | — | [test_git_diff_reports_only_newly_isolated_functions](../../../tests/architecture/core/test_python_usage.py#L63) |
| 各障害の操作列に実装テストがあり、全件の成功と不変条件の反例を必須CIで照合する。 | — | [test_recovery_contracts](../../../tests/architecture/core/test_recovery_contracts.py#L16) |
| 失敗・エラー・スキップ・未実行・重複したケースはいずれも成功として扱わない。 | — | [test_recovery_report_rejects_incomplete_results](../../../tests/architecture/core/test_recovery_contracts.py#L52) |
| ブランチ、PR件名・本文、コミットのいずれかで示された機能追加には新規要件を求める。 | — | [test_feature_signals_require_new_item](../../../tests/architecture/core/test_requirement_maintenance.py#L37) |
| 既存の履歴の使い回しを拒否し、同じPRで追記した日付と理由だけを受け付ける。 | — | [test_changed_item_requires_new_reason](../../../tests/architecture/core/test_requirement_maintenance.py#L56) |
| 実装だけの差分ではテンプレート内のコメントを除き、要件が変わらない理由を求める。 | — | [test_runtime_change_declares_impact](../../../tests/architecture/core/test_requirement_maintenance.py#L75) |
| PRの本文変更でも要件差分を検査し、同一コミットで受入テストの証跡を生成する。 | — | [test_pull_request_checks_requirements_and_evidence](../../../tests/architecture/core/test_requirement_maintenance.py#L89) |
| DB移行や配備設定だけの差分でも要件が変わらない理由を求める。 | スキーマ移行の変更にも影響申告が必要である<br>公開経路を決める配備設定の変更にも影響申告が必要である<br>移行元を決める設定の変更にも影響申告が必要である | [test_data_and_deployment_change_declares_impact](../../../tests/architecture/core/test_requirement_maintenance.py#L140) |
| 各層の違反をインポートの別名・相対参照・完全修飾名でも行番号付きで報告する。 | — | [test_boundary_checker_rejects_cross_layer_imports](../../../tests/architecture/core/test_rule_checks.py#L17) |
| APIのジョブ受付、エージェントのガイド共有、モデル内の参照を許可する。 | — | [test_boundary_checker_accepts_supported_collaboration](../../../tests/architecture/core/test_rule_checks.py#L53) |
| 所属する層を定義していない新規パッケージを検査対象から漏らさない。 | — | [test_new_package_requires_layer_rules](../../../tests/architecture/core/test_rule_checks.py#L66) |
| コード例の日本語を表題に数えず、例の後に続く日本語の表題を採用する。 | — | [test_document_checker_uses_title_outside_code_examples](../../../tests/architecture/core/test_rule_checks.py#L72) |
| 新しい配下の文書と生成設計書を自動で検査し、ビルドの一時コピーを除外する。 | — | [test_project_discovery_includes_new_components](../../../tests/architecture/core/test_rule_checks.py#L79) |
| 取得元が可変または重みのハッシュが不正なモデルについて両方の原因を報告する。 | — | [test_model_checker_rejects_unpinned_weight](../../../tests/architecture/core/test_rule_checks.py#L93) |
| クラス内の非同期テストも説明の検査対象に含め、補助関数を除く。 | — | [test_case_discovery_includes_async_class_methods](../../../tests/architecture/core/test_rule_checks.py#L101) |
| 正常な説明を受け付け、英語だけの説明・複数行・短すぎる説明を検出する。 | — | [test_case_explanation_requires_one_japanese_sentence](../../../tests/architecture/core/test_rule_checks.py#L110) |
| 三つの役割がそろった配布物は通過し、一つでも定義が欠けると失敗する。 | — | [test_model_distribution_requires_all_three_roles](../../../tests/architecture/core/test_rule_checks.py#L117) |
| 同階層と親階層からの相対インポートを、別名に左右されず元の行番号と絶対名で報告する。 | — | [test_relative_imports_resolve_with_original_line_numbers](../../../tests/architecture/core/test_rule_checks.py#L130) |
| 日本語のモジュール説明を受理し、旧コメント形式と重複した英訳を検出する。 | — | [test_module_purpose_requires_one_japanese_docstring](../../../tests/architecture/core/test_rule_checks.py#L144) |
| DB層はHTTPのルーターに依存しない | — | [test_persistence_has_no_http_dependencies](../../../tests/architecture/database/test_persistence.py#L6) |
| 各テーブルと同名のファイルにモデルを1件置き、全モデルを共通のメタデータに登録する。 | — | [test_model_files_match_registered_tables](../../../tests/architecture/database/test_persistence.py#L16) |
| 登録済みの全表で主キーと繰り返し列を調べ、所属・既読・集計・公開版の業務キーを照合する。 | — | [test_tables_preserve_relational_keys](../../../tests/architecture/database/test_relational_design.py#L53) |
| 代理キーだけでは関係の重複を許すこと、連番列と利用者属性の転記を検出できることを確認する。 | — | [test_relational_rules_detect_redundancy](../../../tests/architecture/database/test_relational_design.py#L59) |
| 各パッケージの配布コードとDB移行にSQL文字列を組み立てる変更があれば失敗する。 | — | [test_sql_strings_are_parameterized](../../../tests/architecture/database/test_sql_injection.py#L13) |
| 生SQLの入口とサンプル商品の問い合わせには固定のSQL文を渡す。 | — | [test_raw_sql_uses_fixed_templates](../../../tests/architecture/database/test_sql_injection.py#L71) |
| 業務テーブルと移行版管理テーブルに同名のQuint仕様が一つずつある。 | — | [test_each_physical_table_has_one_model](../../../tests/architecture/database/test_table_contracts.py#L11) |
| 全表のモデル検査、移行の往復とCRUD観測の失敗が変更提案の合否に伝わる。 | — | [test_table_verification_blocks_merge](../../../tests/architecture/database/test_table_contracts.py#L18) |
| 監査履歴の索引を外すと全件走査と索引の利用漏れを検出し、別の検索の許可では通過しない。 | — | [test_query_plan_regressions](../../../tests/architecture/database/test_table_contracts.py#L52) |
| DDLと測定コードの変更を判定し、大量データ検証を必須ジョブで実行して測定結果を保存する。 | — | [test_database_scale_gate](../../../tests/architecture/database/test_table_contracts.py#L80) |
| 対象表の全件走査、検索と無関係な索引、P95の上限超過をそれぞれ検出する。 | — | [test_database_scale_regressions](../../../tests/architecture/database/test_table_contracts.py#L108) |
| 全画面で機能ごとの定義を検査し、共通コードへの画面登録と個別画面間の直接依存を検出する。 | — | [test_portal_screens_keep_their_feature_boundaries](../../../tests/architecture/frontend/test_frontend_screens.py#L15) |
| 分類配下の画面が共通の表示部品を組み合わせられる。 | — | [test_feature_can_compose_components](../../../tests/architecture/frontend/test_frontend_screens.py#L32) |
| 画面定義の欠落、空の宣言、別モジュールからの丸ごと転送を検出する。 | — | [test_feature_requires_local_screen_declaration](../../../tests/architecture/frontend/test_frontend_screens.py#L43) |
| 共通コードに移した画面一覧と、別名で取り込んだ個別画面の両方を検出する。 | — | [test_shared_code_cannot_own_or_import_an_individual_screen](../../../tests/architecture/frontend/test_frontend_screens.py#L55) |
| 画面間の相対インポートと共通レイアウトへの逆向き依存を行番号付きで検出する。 | — | [test_feature_cannot_depend_on_another_screen_or_the_shell](../../../tests/architecture/frontend/test_frontend_screens.py#L64) |
| 共通レイアウトへのURL別の条件分岐を検出し、通知やガイドへのリンクを許可する。 | — | [test_shared_layout_delegates_route_dispatch](../../../tests/architecture/frontend/test_frontend_screens.py#L74) |
| 遷移時の状態破棄を許可し、共通ナビゲーションに戻した画面別API取得を検出する。 | — | [test_page_loading_stays_in_the_feature](../../../tests/architecture/frontend/test_frontend_screens.py#L89) |
| 部品からの画面参照とページ内の独自描画を別名・相対インポートでも検出する。 | — | [test_components_cannot_import_pages_and_pages_cannot_define_widgets](../../../tests/architecture/frontend/test_frontend_screens.py#L99) |
| フロントのソース先頭行と公開関数の説明が日本語で記述されていることを確認する。 | — | [test_frontend_source_describes_files_and_public_functions](../../../tests/architecture/frontend/test_frontend_screens.py#L110) |
| スタイルとマークアップは、各形式のコメントで先頭に日本語の説明を書く。 | — | [test_markup_and_styles_require_a_japanese_comment](../../../tests/architecture/frontend/test_frontend_screens.py#L121) |
| 全画面の巡回が、折りたたみの展開前後に操作と表の余白を実測することを保証する。 | — | [test_all_screen_layouts_measure_spacing_before_and_after_expansion](../../../tests/architecture/frontend/test_frontend_screens.py#L149) |
| 一覧にある全タスクカードが、表示位置を記憶する共通の詳細操作を経由する。 | — | [test_task_cards_use_shared_history_action](../../../tests/architecture/frontend/test_frontend_screens.py#L166) |
| 共通の一覧表とスクロール表の上下に、通常のスタイルで最低8pxを確保する。 | — | [test_table_containers_provide_shared_block_spacing](../../../tests/architecture/frontend/test_frontend_screens.py#L186) |
| 共通ボタンの配色を直書きした画面や、画面移動に実行用の配色を割り当てた箇所を検出する。 | — | [test_portal_buttons_declare_their_intent](../../../tests/architecture/frontend/test_frontend_screens.py#L206) |
| 記事や手順の追加、実操作テストの削除、手順番号の過不足を検出する。 | — | [test_every_guide_step_has_an_operation_test](../../../tests/architecture/frontend/test_guide_coverage.py#L21) |
| 記事の成功だけでは実操作の代わりにならず、スキップ・失敗・エラー・未実行も成功に数えない。 | — | [test_incomplete_guide_evidence_is_rejected](../../../tests/architecture/frontend/test_guide_coverage.py#L49) |
| 全記事の本文・結果・クイックスタートにある引用名を実装または実画面で照合する同じ手順の赤枠に限定する。 | — | [test_all_guide_references_match_their_screens](../../../tests/architecture/frontend/test_guide_wording.py#L74) |
| 同じ画面に存在する理由欄や保存メッセージを取り違えたり、一覧の時刻をUTCと説明したりすると失敗する。 | — | [test_guide_explains_review_outcomes_and_time_basis](../../../tests/architecture/frontend/test_guide_wording.py#L89) |
| 画面を横断して全入力と形式モデルを双方向に照合し、登録や必須判定の伝播漏れを検出する。 | — | [test_inputs_have_model_cases](../../../tests/architecture/frontend/test_input_labels.py#L133) |
| 全項目の再生成とテスト実行結果の照合が必須の形式検査に含まれることを確認する。 | — | [test_input_case_execution_is_required](../../../tests/architecture/frontend/test_input_labels.py#L145) |
| 対象の編集画面または配色検査がスキップされた実行記録ではCIを通さない。 | — | [test_skipped_editor_evidence_fails](../../../tests/architecture/frontend/test_input_labels.py#L175) |
| 新規項目の未登録、他項目の流用、固定値による上書き、見出し欠落を拒否する。 | — | [test_input_model_rejects_bypasses](../../../tests/architecture/frontend/test_input_labels.py#L187) |
| 保存APIの必須項目が増えたときは自動補完・固定値・画面入力の対応を見直す。 | — | [test_listing_required_fields_match_save_contract](../../../tests/architecture/frontend/test_input_labels.py#L200) |
| 編集・所属・プロフィールの登録ルートと包括ルートに実画面の照合ケースを必須とする。 | — | [test_edit_routes_have_rendered_cases](../../../tests/architecture/frontend/test_input_labels.py#L215) |
| 起動画面が読む静的資材を照合し、参照のないファイルと参照先の欠落を検出する。 | — | [test_public_files_match_portal_references](../../../tests/architecture/frontend/test_public_assets.py#L23) |
| CDKスタックが各コンポーネントを組み立て、コンポーネントからスタックを参照しない。 | — | [test_components_do_not_import_the_stack](../../../tests/architecture/infra/test_stack.py#L11) |
| CDKの回帰テストに全リソースの用途を検査するアサーションが存在する。 | — | [test_cdk_description_assertion_is_present](../../../tests/architecture/infra/test_stack.py#L26) |
| 合成した全アプリ関数の実際の入口に、共通のログコンテキストが設定されている。 | — | [test_lambda_handlers_use_trace_context](../../../tests/architecture/infra/test_stack.py#L40) |
| 全配布アプリで標準出力・ロガー・コンソールへの直接書き込みを検出する。 | — | [test_application_logs_use_contract](../../../tests/architecture/logging/test_contract.py#L83) |
| 取り込み時や代入時に別名を付けても、独自のログ出力を検出する。 | — | [test_output_aliases_are_checked](../../../tests/architecture/logging/test_contract.py#L95) |
| 項目・和名・説明・全列挙値を型から生成し、保存した定義書との差分を検出する。 | — | [test_log_document_matches_contract](../../../tests/architecture/logging/test_contract.py#L110) |
| 共通ログのwheelがバックエンドを含む他の配布単位に依存せずに使える。 | — | [test_logging_library_is_standalone](../../../tests/architecture/logging/test_distribution.py#L10) |
| エージェントが使う推論モデルの役割、取得元、ハッシュを検査する。 | — | [test_model_distributes_pinned_weights](../../../tests/architecture/model/test_distribution.py#L7) |
| 推論関数の配布物から業務パッケージを読み込まずにハンドラーを起動準備できる。 | 判定関数は業務パッケージなしで読み込める<br>生成関数は業務パッケージと判定用依存なしで読み…47984 tokens truncated…にいるときは招待と権限付与の両方を省く。 | — | [test_existing_admin_skips_writes_in_both_jobs](../../../packages/tools/tests/test_bootstrap_admin.py#L55) |
| 同名ユーザーが存在して作成に失敗したときは権限付与用の出力を残さない。 | — | [test_collision_never_adopts_an_existing_account](../../../packages/tools/tests/test_bootstrap_admin.py#L64) |
| 招待と同じプールとユーザーなら初回ログイン用の管理権限を付与する。 | — | [test_grant_only_invited_user](../../../packages/tools/tests/test_bootstrap_admin.py#L75) |
| 招待後に同名の別ユーザーに置き換わったときは権限を付与しない。 | — | [test_replaced_user_cannot_be_promoted](../../../packages/tools/tests/test_bootstrap_admin.py#L97) |
| 招待後にスタックのプールが置き換わったときはユーザーを操作しない。 | — | [test_pool_replacement_stops_grant](../../../packages/tools/tests/test_bootstrap_admin.py#L108) |
| 招待先を設定していないときはアカウントを作成しない。 | — | [test_missing_recipient_stops_before_creation](../../../packages/tools/tests/test_bootstrap_admin.py#L117) |
| AWS CLI の照会結果を読み取り、グループ追加で応答が空でも成功する。 | — | [test_cli_returns_json_and_handles_empty_responses](../../../packages/tools/tests/test_bootstrap_admin.py#L126) |
| AWS CLI が失敗したときは操作名を示し、引数の招待先を例外に含めない。 | — | [test_cli_error_hides_invitation_address](../../../packages/tools/tests/test_bootstrap_admin.py#L139) |
| 収集順が変わっても重複や漏れなく分割し、同じファイルの条件を同じ組に置く。 | — | [test_partition_is_complete_stable_and_keeps_variants](../../../packages/tools/tests/test_ci_browser_shards.py#L40) |
| 各組が全収集結果と選択結果を保存し、担当外のテストを実行しない。 | — | [test_collection_records_all_nodes_and_runs_only_its_shard](../../../packages/tools/tests/test_ci_browser_shards.py#L48) |
| 両組のJUnit・実行分岐・画面証跡を再実行せずに既存形式へ合算する。 | — | [test_merge_preserves_all_nodes_arcs_and_evidence](../../../packages/tools/tests/test_ci_browser_shards.py#L62) |
| 収集済みの条件が欠落・重複しているJUnitを合格として集約しない。 | — | [test_missing_or_duplicate_junit_is_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L77) |
| 組の欠落・異なる先端コミット・未収集の条件を拒否する。 | — | [test_missing_or_foreign_shard_is_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L94) |
| 分岐のない計測・欠けた計測・異なる内容の同名画面証跡を拒否する。 | — | [test_coverage_and_artifact_collision_are_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L112) |
| 分割実行でも既存のカバレッジ計測器とJUnit出力規約を使用する。 | — | [test_run_shard_uses_same_coverage_runner](../../../packages/tools/tests/test_ci_browser_shards.py#L133) |
| 不正な分割数や番号を拒否し、正しい場合だけ同じ先端で実行または合算する。 | — | [test_cli_rejects_invalid_shards_and_dispatches](../../../packages/tools/tests/test_ci_browser_shards.py#L145) |
| 誤った分割番号・分割数・重複収集・未識別JUnitを拒否する。 | — | [test_manifest_metadata_and_unidentified_junit_are_rejected](../../../packages/tools/tests/test_ci_browser_shards.py#L169) |
| 説明文のみの変更は既存の全体カバレッジを引き継ぎ、実行環境の準備を省ける。 | — | [test_docs_reuse_complete_report](../../../packages/tools/tests/test_ci_scope.py#L21) |
| 要件の受入層と同時変更を合わせ、参照不明や削除では全検証に戻す。 | — | [test_requirement_scope_includes_acceptance_suites](../../../packages/tools/tests/test_ci_scope.py#L29) |
| 単体テストの変更は該当層に絞り、複数層の変更は両方を選ぶ。 | — | [test_component_tests_and_mixed_changes](../../../packages/tools/tests/test_ci_scope.py#L49) |
| CSSは画面の検証を行い、認証クライアントの変更ではCognitoの画面操作も確認する。 | — | [test_css_and_authentication_have_different_consumers](../../../packages/tools/tests/test_ci_scope.py#L62) |
| 画面のビルド処理を変えるとCSS解析とコード解析の規則も検査する。 | — | [test_frontend_builder_runs_stylesheet_and_design_policy_tests](../../../packages/tools/tests/test_ci_scope.py#L72) |
| インフラの実装変更ではCDK・監査・AWSの画面連携に必要な環境を用意する。 | — | [test_infra_and_aws_require_browser_and_assets](../../../packages/tools/tests/test_ci_scope.py#L81) |
| 計測対象コードの変更時は以前に実行行を記録した層も再計測する。 | — | [test_measured_source_invalidates_suites_that_executed_it](../../../packages/tools/tests/test_ci_scope.py#L90) |
| 保存結果がない層は比較元での補完対象にし、PRの実行対象とは区別する。 | — | [test_missing_coverage_never_becomes_a_partial_baseline](../../../packages/tools/tests/test_ci_scope.py#L99) |
| 未知の領域・依存ロック・CI定義を変更した場合は全検証を選ぶ。 | — | [test_unknown_or_shared_input_runs_all_checks](../../../packages/tools/tests/test_ci_scope.py#L111) |
| 日本語と空白を含むパスの移動と削除を移動元も含めて判定する。 | — | [test_git_diff_includes_deleted_and_both_renamed_paths](../../../packages/tools/tests/test_ci_scope.py#L125) |
| 全領域の実行行と未実行行を区別し、未読込のモデルとインフラの入口も分母に含める。 | — | [test_coverage_includes_all_runtime_layers_and_unexecuted_files](../../../packages/tools/tests/test_ci_scope.py#L147) |
| 画面変更時はその画面を実行した別の層を再計測し、無関係な層の結果を再利用する。 | — | [test_changed_screen_invalidates_only_suites_that_executed_it](../../../packages/tools/tests/test_ci_scope.py#L188) |
| 旧形式または異なる計測条件の結果は再利用せず、同じ条件の結果だけを使う。 | — | [test_cache_requires_same_coverage_policy](../../../packages/tools/tests/test_ci_scope.py#L202) |
| 比較元でブラウザーのタイムアウトだけが起きた場合に限り再計測する。 | — | [test_baseline_retry_requires_only_browser_timeouts](../../../packages/tools/tests/test_ci_scope.py#L213) |
| エージェントとモデルの変更で単体・API結合・構造・型・配布物の検査を選ぶ。 | — | [test_agent_sources_select_agent_consumers_and_deployment_checks](../../../packages/tools/tests/test_ci_scope.py#L228) |
| 移動前と同じ範囲の総カバレッジを比較に使い、古いパスのスイート別結果は再利用しない。 | — | [test_moved_agent_reuses_only_aggregate_baseline](../../../packages/tools/tests/test_ci_scope.py#L244) |
| 間接依存の更新は利用パッケージに絞り、移動した依存は変更前と変更後の両方を検証する。 | — | [test_lock_changes_follow_transitive_old_and_new_consumers](../../../packages/tools/tests/test_ci_scope.py#L261) |
| Lambdaが使う各依存宣言と推移的なロック変更は、合成と監査の両方を選ぶ。 | — | [test_lambda_dependency_changes_select_the_audit](../../../packages/tools/tests/test_ci_scope.py#L290) |
| mainは同じ計測条件で索引もある層だけを引き継ぎ、定期検証は全層を実行する。 | — | [test_main_remeasures_missing_parts_and_all_nightly](../../../packages/tools/tests/test_ci_scope.py#L304) |
| テンプレートだけの差分でも正本が指定する受入層を実行し、AWS試験を限定しない。 | — | [test_template_plan_includes_canonical_acceptance](../../../packages/tools/tests/test_ci_scope.py#L338) |
| 独立ジョブで取得したパッケージのJUnitとカバレッジを再実行せず全体に合算する。 | — | [test_parallel_package_reports_are_combined_without_rerunning](../../../packages/tools/tests/test_ci_scope.py#L365) |
| フック用リポジトリの生成処理を変えるとフックとツールの回帰テストを選ぶ。 | — | [test_git_hook_fixture_scope](../../../packages/tools/tests/test_ci_scope.py#L391) |
| 計測器、共有ログ、ビルドや検証ツールの変更が必要な消費側の検証を選ぶ。 | — | [test_shared_build_and_runtime_changes_select_consumers](../../../packages/tools/tests/test_ci_scope.py#L397) |
| ブラウザーの失敗は集約前に拒否し、成功した並列スイートのJUnitを一度だけ統合する。 | — | [test_partial_browser_result_blocks_aggregation](../../../packages/tools/tests/test_ci_scope.py#L440) |
| 受入テストの参照先が存在しない場合は実行計画を作らない。 | — | [test_invalid_acceptance_reference_stops_plan](../../../packages/tools/tests/test_ci_scope.py#L468) |
| 正常コードを変更せず、一時コピーの変更行を記録して重複する置換元を拒否する。 | — | [test_mutate_requires_unique_anchor](../../../packages/tools/tests/test_compare_decision_types.py#L12) |
| 期待する行と診断種別が一致する場合だけ検出済みとして数える。 | Pyrightの引数型違反<br>tyの引数型違反<br>mypyの引数型違反 | [test_relevant_diagnostic_requires_rule_and_line](../../../packages/tools/tests/test_compare_decision_types.py#L32) |
| チェッカーが全ファイルを成功扱いしても、変異を見逃したらゲートを失敗させる。 | — | [test_regression_fails_on_missing_diagnostic](../../../packages/tools/tests/test_compare_decision_types.py#L39) |
| 各検査器の実際の出力形式を読み、対象ファイル・行・規則が一致した診断だけを数える。 | JSONのゼロ起点の行と規則名を照合する<br>GitLab形式の行と規則名を照合する<br>JSON Linesの注記を除き、エラー行と規則名を照合する | [test_diagnostic_output_counts_only_matching_file_and_rule](../../../packages/tools/tests/test_compare_decision_types.py#L62) |
| 配布元と補完後を同一環境で比較し、配布元用設定から補完スタブだけを除く。 | — | [test_upstream_uses_same_interpreter_without_local_stubs](../../../packages/tools/tests/test_compare_decision_types.py#L111) |
| すべての試行で方向と判定幅が揃う場合だけ改善・悪化を報告する。 | — | [test_paired_measurements](../../../packages/tools/tests/test_compare_generation.py#L10) |
| 実行順、同一生成器、出力差異、入力や依存の差、未完走での判定を確認する。 | — | [test_generation_rejects_changed_conditions](../../../packages/tools/tests/test_compare_generation.py#L26) |
| 検査の直前の説明と実行条件を対応付け、シェル文字列内の偽コメントを無視する。 | — | [test_workflow_comments_follow_steps](../../../packages/tools/tests/test_completion.py#L10) |
| ブランチの下限・低下幅を合成し、非同期テストとクラスの説明を定義行から取得する。 | — | [test_rule_changes_and_test_edits_reach_document](../../../packages/tools/tests/test_completion.py#L30) |
| 旧方式で測った成果物は比較元に階層付き画面がなく計測器の他の部分が一致するときだけ使う。 | — | [test_flat_baseline_requires_equivalent_file_selection](../../../packages/tools/tests/test_coverage_baseline.py#L8) |
| 開発ツール移動前の2種類の配置と移動後の配置で、比較元のビルダーを選ぶ。 | — | [test_baseline_resolves_its_own_frontend_builder](../../../packages/tools/tests/test_coverage_baseline.py#L63) |
| 計測器の冒頭だけが旧コメント形式なら保存済みの比較値を使い、処理が変われば再計測する。 | — | [test_baseline_matches_previous_japanese_header_only](../../../packages/tools/tests/test_coverage_baseline.py#L76) |
| 新しい計測ディレクトリが比較元に存在せず他の設定が一致するときだけ計測結果を再利用する。 | — | [test_new_package_preserves_only_equivalent_baseline](../../../packages/tools/tests/test_coverage_baseline.py#L94) |
| 固定の作成ルートが増減したとき、一覧の親と必須の中止ケースの対応漏れを検出する。 | — | [test_creation_routes_have_cancellation_cases](../../../packages/tools/tests/test_creation_requirements.py#L7) |
| 空の出力先で生成した台帳が掲載版とバイト単位で一致する。 | — | [test_crypto_inventory_matches_published_page](../../../packages/tools/tests/test_crypto_inventory.py#L10) |
| 検証側だけの方式変更と評価から漏れた用途を個別に検出する。 | — | [test_unreviewed_algorithm_requires_reassessment](../../../packages/tools/tests/test_crypto_inventory.py#L18) |
| コミットフックが規約に沿った件名を許可し、規約外の件名を理由付きで拒否する。 | — | [test_commit_message_hook](../../../packages/tools/tests/test_delivery_contracts.py#L14) |
| mainへのマージを検証した後だけOIDCで配備し、PRでは検証を実行する。 | — | [test_merge_deploy_workflow](../../../packages/tools/tests/test_delivery_contracts.py#L32) |
| 変異後のアサーション失敗を検出に数え、収集エラーやスキップを検出件数から除く。 | — | [test_mutation_verdict](../../../packages/tools/tests/test_delivery_contracts.py#L61) |
| 配備元のコミットに関数別タグを作り、再実行と既存タグの衝突を区別する。 | — | [test_release_tags_record_published_commit](../../../packages/tools/tests/test_delivery_contracts.py#L75) |
| 同じ実行を記録した障害が終了していても二つ目のIssueを起票しない。 | — | [test_repeat_of_recorded_run](../../../packages/tools/tests/test_deploy_issue_feedback.py#L58) |
| 同じ試験の別実行が失敗した場合は独立した実行へのリンクを一度記録する。 | — | [test_separate_board_failure](../../../packages/tools/tests/test_deploy_issue_feedback.py#L63) |
| 番号が前方一致する実行や利用者による参照では新規障害の通知を抑止しない。 | — | [test_unrelated_reference](../../../packages/tools/tests/test_deploy_issue_feedback.py#L69) |
| 既存記録を取得できなければ通知処理を失敗させて再試行可能にする。 | — | [test_listing_failure](../../../packages/tools/tests/test_deploy_issue_feedback.py#L78) |
| RFC 6238 の公開テストベクトルから Cognito 用の6桁コードを生成する。 | — | [test_totp_reference_vector](../../../packages/tools/tests/test_deployed_account.py#L8) |
| スタック出力の HTTPS 配信元を受け付け、別ホストやパスを含む設定を拒否する。 | — | [test_portal_origin](../../../packages/tools/tests/test_deployed_account.py#L13) |
| Bearerの送信先にはHTTPSのAPI Gateway標準エンドポイントだけを受け付ける。 | — | [test_gateway_origin](../../../packages/tools/tests/test_deployed_account.py#L22) |
| 専用ユーザーの識別子と一般利用者権限がすべて一致した場合に確認を通過する。 | — | [test_only_expected_consumer](../../../packages/tools/tests/test_deployed_account.py#L37) |
| 認証後試験の失敗で本文やローカル変数を出力せず、失敗した検査の行を識別できる。 | — | [test_deployed_failure_reports_only_source_location](../../../packages/tools/tests/test_deployed_account.py#L53) |
| 全APIの入出力を出力し、再生成時に不要な文書を取り除く | — | [test_all_routes_inputs_outputs_and_cleanup](../../../packages/tools/tests/test_design.py#L14) |
| 各ルートと画面を一度だけ掲載し、各アクションのCedar条件がOpenAPIの定義と一致する。 | — | [test_cedar_permissions_match_openapi_and_routes](../../../packages/tools/tests/test_design.py#L61) |
| 全画面と全APIを掲載し、画面固有の取得・送信・未特定の通信を両方向から確認できる。 | — | [test_screen_api_usage_in_both_directions](../../../packages/tools/tests/test_design.py#L124) |
| 各テーブルの定義から同じ物理名のQuint仕様を開ける。 | — | [test_database_definitions_link_each_table_model](../../../packages/tools/tests/test_design.py#L176) |
| CRUD表の全APIを個別設計書の根拠と照合できる | — | [test_crud_matrices_cover_all_routes_and_match_per_api_evidence](../../../packages/tools/tests/test_design.py#L187) |
| ORMの操作と条件付きAWS書き込みを設計解析で追跡できる | — | [test_sqlalchemy_and_conditional_aws_writes](../../../packages/tools/tests/test_design.py#L224) |
| 相対インポートと再帰をたどり、動的SQLを識別できる | — | [test_sql_sources_relative_import_recursion_and_dynamic_sql](../../../packages/tools/tests/test_design.py#L246) |
| UTF-8の正常な文書を許可し、異常な符号化や改行を検出する | — | [test_text_policy](../../../packages/tools/tests/test_design.py#L266) |
| OpenAPIの通信上の項目名を保ち、用途に応じた和名を表示する | — | [test_openapi_preserves_wire_names_and_labels_them_in_context](../../../packages/tools/tests/test_design.py#L273) |
| 過去に保存した独自項目を返しつつ、公開する入れ子の型をフィールド宣言から取得する。 | — | [test_nested_contracts_preserve_legacy_records_and_follow_field_annotations](../../../packages/tools/tests/test_design.py#L299) |
| 移管する4表の取得・追加・削除を識別し、単純削除では移管先への書き込みに到達しない。 | — | [test_unit_transfer_and_delete_crud](../../../packages/tools/tests/test_design.py#L324) |
| 型が不明な行は要確認に残し、再代入された引数による条件では書き込み候補を残す。 | — | [test_unknown_row_and_reassigned_guard_remain_conservative](../../../packages/tools/tests/test_design.py#L344) |
| Task の導入版と環境別の変数・シークレットをワークフローの値で掲載する。 | — | [test_entrypoints_follow_workflow_changes](../../../packages/tools/tests/test_entrypoints.py#L8) |
| 無関係なモデル、生成JSONの編集、表示段落の例外では業務ルールの変更を通さない。 | — | [test_business_policy_requires_its_quint_domain](../../../packages/tools/tests/test_formal_changes.py#L44) |
| 表示段落には理由と実装テストを求め、開発工程の指定は開発者の方針に限る。 | — | [test_implementation_only_policy_requires_category_reason_and_test](../../../packages/tools/tests/test_formal_changes.py#L56) |
| 既存の業務ルールを表示例外に置き換えたり要件ごと削除したりすると元のモデル差分が必要になる。 | — | [test_removed_quint_policy_cannot_downgrade_to_display](../../../packages/tools/tests/test_formal_changes.py#L84) |
| 要件の改名や段落の並べ替えは許可し、相手ブランチだけのモデル更新を借用できない。 | — | [test_renamed_item_and_other_branch_use_merge_base](../../../packages/tools/tests/test_formal_changes.py#L99) |
| 参照ケースの追加・既存操作の更新を認め、共通宣言や他の履歴だけの変更を拒否する。 | — | [test_referenced_run_requires_a_changed_history](../../../packages/tools/tests/test_formal_changes.py#L118) |
| 同じモデルの別方針を更新しても、削除した方針のケースに差分が必要になる。 | — | [test_removed_clause_requires_its_own_case_in_the_same_domain](../../../packages/tools/tests/test_formal_changes.py#L183) |
| 新しいモデルの宣言を差分として認め、不正な形式参照はCLIで理由を返して拒否する。 | — | [test_new_model_and_invalid_reference_at_cli](../../../packages/tools/tests/test_formal_changes.py#L196) |
| 文言修正の理由は指定した既存条件だけに有効で、次のPRには引き継がれない。 | — | [test_editorial_reason_is_scoped_to_existing_condition](../../../packages/tools/tests/test_formal_changes.py#L217) |
| 要件を変えずに参照モデルを変えると失敗し、別の要件への履歴追記では解除されない。 | — | [test_model_change_requires_referencing_history](../../../packages/tools/tests/test_formal_changes.py#L237) |
| 条件IDの下に説明と箇条書きを併記しても、続く複数の検証先を同じ条件に対応させる。 | — | [test_condition_contains_multiple_paragraphs_and_list](../../../packages/tools/tests/test_formal_changes.py#L250) |
| 表題を直しても登録済みの要件IDを変更した場合は拒否する。 | — | [test_requirement_id_survives_title_edit](../../../packages/tools/tests/test_formal_changes.py#L258) |
| 元のHEADと同じツリーで独立した履歴を作り、空のリモートに作成・早送りできる。 | 完全な履歴から初期化する<br>深さ1の履歴から初期化する | [test_independent_history](../../../packages/tools/tests/test_git_hook_fixture.py#L22) |
| 結果ファイルや画面が欠けたら不合格とし、そろった場合は画像・実行日時・リソースを表示する。 | — | [test_html_report_tracks_missing_results_and_renders_artifacts](../../../packages/tools/tests/test_html_report.py#L9) |
| 別の操作で同じ500を観測しても、未検証の操作とステータスを報告する。 | — | [test_missing_status_is_scoped_to_the_operation](../../../packages/tools/tests/test_http_contracts.py#L15) |
| デモを含むバックエンド仕様を生成し、公開商品ごとにその仕様・テスト・URL接頭辞を対応させる。 | — | [test_contract_runner_measures_every_published_api](../../../packages/tools/tests/test_http_contracts.py#L30) |
| 商品テストのHTTP応答を実測し、仕様に未観測のステータスが増えたら操作と番号を報告する。 | — | [test_contract_measurement_uses_real_responses](../../../packages/tools/tests/test_http_contracts.py#L55) |
| HTTP本文の契約違反でテストが失敗した場合、過去の計測レポートがあっても検証を失敗にする。 | — | [test_contract_measurement_propagates_a_failing_test](../../../packages/tools/tests/test_http_contracts.py#L75) |
| パスの説明や共通パラメーターだけの仕様は、検査済みの操作がないため拒否する。 | — | [test_contract_requires_public_operations](../../../packages/tools/tests/test_http_contracts.py#L106) |
| 計測処理がレポートを書かなかった場合は、同じ仕様の過去の合格結果を採用しない。 | — | [test_measurement_fails_if_the_current_report_is_absent](../../../packages/tools/tests/test_http_contracts.py#L113) |
| 各リソースを所属別に掲載し、配列・参照・埋め込みJSONを項目ごとの行に展開する。 | — | [test_component_parameter_sheet](../../../packages/tools/tests/test_infrastructure_docs.py#L11) |
| 所属が欠けたリソースは論理IDを示して生成を止める。 | — | [test_missing_component_identifies_resource](../../../packages/tools/tests/test_infrastructure_docs.py#L77) |
| 空白だけの用途は、該当するリソース名を示して設計書の生成を止める。 | — | [test_missing_resource_description](../../../packages/tools/tests/test_infrastructure_docs.py#L85) |
| ネストした定義と設定値を同じ行に掲載し、同じ英文を一度だけ翻訳して説明の変更分を更新する。 | — | [test_schema_translation_delta](../../../packages/tools/tests/test_infrastructure_docs.py#L97) |
| 東京用の索引でスキーマを解決し、取得済みの配布物を検証して再利用する。 | — | [test_region_schemas_and_verified_download](../../../packages/tools/tests/test_infrastructure_docs.py#L170) |
| AWS CDKの同一リソースに属する説明だけを補い、明記された候補と制約を保つ。 | — | [test_documentation_fills_missing_nested_descriptions](../../../packages/tools/tests/test_infrastructure_docs.py#L192) |
| 直接変更とマージを一度ずつ数え、変更した条件と削除直前に読めた原本を表示する。 | — | [test_first_parent_changes_and_deleted_requirement](../../../packages/tools/tests/test_integration_history.py#L28) |
| 識別子導入前の原本を区別し、履歴を途中まで取得した作業ツリーで全件とは判定しない。 | — | [test_pre_identifier_and_incomplete_checkout](../../../packages/tools/tests/test_integration_history.py#L57) |
| 二件のIssueが同じ失敗から回復し、既存の成功を維持する候補だけを採用する。 | — | [test_accepts_shared_reproduction](../../../packages/tools/tests/test_issue_feedback.py#L8) |
| 対象が直っても元の成功が失敗や未実行になった場合は候補を棄却する。 | — | [test_rejects_lost_success](../../../packages/tools/tests/test_issue_feedback.py#L27) |
| 再現失敗・既存の成功・一意なケース識別子が欠ける証跡を拒否する。 | — | [test_requires_comparable_observations](../../../packages/tools/tests/test_issue_feedback.py#L35) |
| 修正前に指定した観測点のアサーションだけが失敗したときに修正候補を採用する。 | — | [test_requires_observed_assertion](../../../packages/tools/tests/test_issue_feedback.py#L56) |
| 同じ依存を別の場所で同期してもLayerが一致し、依存を更新したときだけ内容が変わる。 | — | [test_layer_rebuild_is_reproducible](../../../packages/tools/tests/test_lambda_layer.py#L32) |
| 各Layerが対応する依存群をロックから取り出し、正しいPythonの版で同期する。 | — | [test_each_lambda_layer_exports_its_locked_dependencies](../../../packages/tools/tests/test_lambda_layer.py#L57) |
| 関数と2層の展開後サイズを合算し、上限の1バイト手前まで配備を許可する。 | — | [test_model_package_limit_includes_all_uncompressed_layers](../../../packages/tools/tests/test_lambda_layer.py#L86) |
| 共通ログのwheelを2回配布して同じZIPになり、版とモジュールをLayerだけから読み込める。 | — | [test_logging_wheel_layer_is_reproducible](../../../packages/tools/tests/test_lambda_layer.py#L103) |
| 認可・アクセス・非同期処理・モデル・DB移行のイベントが正しい出力元に対応する。 | — | [test_route_and_lambda_log_inventory](../../../packages/tools/tests/test_log_inventory.py#L8) |
| 二つ目の操作の要件欠落を検出し、廃止操作にも変更原本内の受入先を求める。 | — | [test_each_changed_operation_requires_its_acceptance](../../../packages/tools/tests/test_operation_requirements.py#L15) |
| スキーマの制約変更と、非掲載ルートの処理変更の影響先を区別する。 | — | [test_contract_includes_referenced_schema_and_handler](../../../packages/tools/tests/test_operation_requirements.py#L32) |
| 五つの転送メソッド、接続確認、旧在庫パスを実際のアプリの登録から取得する。 | — | [test_registered_gateway_probe_and_default_mount](../../../packages/tools/tests/test_operation_requirements.py#L62) |
| 両コミットを別の作業ツリーで読み取り、未対応の追加操作で失敗しても比較元を片付ける。 | — | [test_compare_uses_the_merge_base_and_cleans_worktree](../../../packages/tools/tests/test_operation_requirements.py#L75) |
| 標準構成の上限件数が税込500円に収まり、もう1件で予算を超える。 | — | [test_monthly_performance_budget](../../../packages/tools/tests/test_performance_budget.py#L11) |
| 予算・p95・成功率・母数を満たす試行だけから最大の成功件数毎秒を表示する。 | — | [test_measured_performance_budget](../../../packages/tools/tests/test_performance_budget.py#L25) |
| 月途中、欠測、試行なし、請求未確定と、タイムアウトを含む実績の境界を区別する。 | — | [test_monthly_observations_and_final_invoice](../../../packages/tools/tests/test_performance_budget.py#L51) |
| 未マージから証跡公開まで、同じ版で実際に実行された最初の未完了工程を表示する。 | — | [test_progress_tracks_actual_deployment](../../../packages/tools/tests/test_pr_progress.py#L8) |
| 取得エラーや実行記録がない場合に完了を表示しない。 | — | [test_unknown_progress_is_incomplete](../../../packages/tools/tests/test_pr_progress.py#L112) |
| 通常・squash・rebaseのPRを統合順に保存し、失敗後は未保存のPRから再開する。 | — | [test_publish_each_merged_pull_once](../../../packages/tools/tests/test_publish_evidence.py#L13) |
| mainの公開ジョブだけが専用環境を使い、Gitの認証と成果物の読み取りを分離する。 | — | [test_evidence_publish_credentials](../../../packages/tools/tests/test_publish_evidence.py#L164) |
| 生JUnitと要件別証跡のアップロードは、対応するマスキングの成功を要求する。 | — | [test_artifacts_upload_after_masking](../../../packages/tools/tests/test_publish_evidence.py#L197) |
| 壊れたHTTP証跡やXMLの本文・末尾も伏せ、バイナリと通常の説明を保つ。 | — | [test_mask_mixed_evidence_before_publication](../../../packages/tools/tests/test_publish_evidence.py#L215) |
| 証跡がまだない場合は終了し、通常ファイルの誤指定は拒否し、出力先のログを伏せる。 | — | [test_mask_command_checks_publication_directory](../../../packages/tools/tests/test_publish_evidence.py#L244) |
| PRの行カバレッジを対象ブランチの最低値と許容低下幅の両方で判定する。 | 下限と低下幅がともに境界なら合格する<br>低下がなくても最低行カバレッジ未満なら失敗する<br>下限を満たしていても低下幅を超えたら失敗する<br>低下幅の判定を無効にしたルールでは下限だけを使う<br>改善した計測は低下幅の判定に合格する | [test_branch_gate](../../../packages/tools/tests/test_required_ci_coverage.py#L77) |
| 複数のルールから厳しい下限と有効な低下幅を選び、行数から正確な割合を得る。 | — | [test_combined_branch_rules_and_exact_measurement](../../../packages/tools/tests/test_required_ci_coverage.py#L94) |
| 保存済みの合算結果を再利用し、取得できない場合だけ比較元コミットを計測する。 | — | [test_baseline_prefers_saved_aggregate_and_measures_missing](../../../packages/tools/tests/test_required_ci_coverage.py#L105) |
| GitHubのブランチルールをJSONで読み、取得したルールから下限を取り出す。 | — | [test_github_rules_are_requested_as_json](../../../packages/tools/tests/test_required_ci_coverage.py#L119) |
| マージ済みPRの計測はツリーの一致と有効な成果物を確認できた場合だけ使用する。 | 同一ツリーの検証済みPRの計測を取得する<br>マージ時に内容が変わったPRの計測を再利用しない<br>有効期限切れの計測を再利用しない | [test_baseline_download_verifies_source_and_artifact](../../../packages/tools/tests/test_required_ci_coverage.py#L155) |
| mainの指定SHAに成功した計測があればPRを検索せずにその成果物を使う。 | — | [test_main_baseline_precedes_merged_pr](../../../packages/tools/tests/test_required_ci_coverage.py#L200) |
| 空の計測や行数の矛盾、計測方針が欠落した成果物を比較元として認めない。 | — | [test_reject_impossible_coverage_baselines](../../../packages/tools/tests/test_required_ci_coverage.py#L218) |
| 要件コマンドが日本語の要件、定義元、共通用語を二つの索引に反映する。 | — | [test_documents_command_generates_linked_indexes](../../../packages/tools/tests/test_required_ci_documents.py#L55) |
| 共通語彙の定義が欠けている要件を索引作成時に不合格とする。 | — | [test_documents_command_rejects_malformed_requirements](../../../packages/tools/tests/test_required_ci_documents.py#L66) |
| 差分の実行予定とJUnit結果を照合し、要件ページと機械判定用XMLの両方を生成する。 | 成功した対象ケースを合格にする<br>失敗を要件ページとJUnitに記録する<br>テストエラーを不合格として記録する<br>対象テストのスキップで未完了とする<br>実行計画にない層は対象外とする | [test_requirement_evidence_command](../../../packages/tools/tests/test_required_ci_documents.py#L126) |
| 同じ単体テストが元の実装で成功し変異で失敗した場合だけ検出に数える。 | 値の変化で対象のテストが失敗すれば検出する<br>変更後も成功するテストを検出に含めない<br>元の実装で失敗するテストを検出に含めない<br>スキップを変異の検出に含めない | [test_local_mutation_compares_target_before_and_after](../../../packages/tools/tests/test_required_ci_mutation.py#L39) |
| 定義だけの差分を層単位で合算し、共通処理や動的定義の変更は全層に戻す。 | — | [test_catalogue_diff_selects_only_affected_layers](../../../packages/tools/tests/test_required_ci_mutation.py#L56) |
| 少数の層は個別に、全層は最大8組で、重複や漏れなく同じ順序で並列実行する。 | — | [test_parallel_groups_cover_each_selected_layer_once](../../../packages/tools/tests/test_required_ci_mutation.py#L81) |
| 変異の対象外のファイルでも同じ配布単位を検査し、実行器を変更した場合は全層を選ぶ。 | — | [test_mutation_layer_selection_tracks_package_and_runner_changes](../../../packages/tools/tests/test_required_ci_mutation.py#L95) |
| 対象別の定義ファイルをすべて実行器に登録し、共通処理の変更では全層を検査する。 | — | [test_every_mutation_catalog_is_selected](../../../packages/tools/tests/test_required_ci_mutation.py#L105) |
| 複数の定義ファイルの変更を合算し、新規ファイルや動的な変更は全層で検証する。 | — | [test_changed_catalog_layers_combines_files](../../../packages/tools/tests/test_required_ci_mutation.py#L118) |
| PR用の実行計画と比較元で補完する計測を分けてGitHubの出力に記録する。 | PRテンプレートのみでも要件に指定した受入層を実行する<br>画面の単体テストの追加ではフロントのスイートだけを選択する | [test_plan_records_changed_suites_and_baseline_gaps](../../../packages/tools/tests/test_required_ci_plan.py#L89) |
| パッケージ別ジョブと集約ジョブのJUnitを残し、合算したXMLに両方の実行行を反映する。 | — | [test_selected_suites_retain_separate_measurements_and_combined_result](../../../packages/tools/tests/test_required_ci_plan.py#L108) |
| テストが失敗したスイート名を示して不合格にし、そのJUnitを保存する。 | — | [test_suite_failure_reports_which_run_failed](../../../packages/tools/tests/test_required_ci_plan.py#L133) |
| 比較元の計測は分岐点のクリーンな作業ツリーで行い、PR側の編集を保持する。 | 全体の比較元には分岐点のテストの行数を使う<br>欠けたスイートだけを比較元で補完する | [test_baseline_measurement_uses_clean_checkout](../../../packages/tools/tests/test_required_ci_plan.py#L158) |
| 変更した分野が必要とするテストと検査を差分計画に含める。 | 共有するガイド検索の変更は推論、画面、APIの検証に波及する<br>共通のガイド本文を変えたら画面と推論の両方を検証する<br>ブラウザー型スタブの変更は型検査とフロント単体を選ぶ<br>スタック全体の変更はインフラ単体と合成・監査を選ぶ<br>共通のログ形式を変えたらAPIと推論・開発ツールの利用箇所も検証する<br>フックの変更はフック検証を起動する<br>要件定義の追加は全層の受入テストを選ぶ<br>生成設計書の変更では設計生成とツール検証を選ぶ<br>サンプルAPIの変更は専用テストと配備・契約の検証を選ぶ<br>実行Layerの変更時は合成と依存監査を実行する<br>推論用配布物の変更時はモデル単体とリソースを検査する<br>チャットジョブの変更時はエージェント単体とAPIの連携を検証する<br>判定ハンドラーの変更時は独立したモデルと配備先のテストを選ぶ<br>AWSの画面操作テストにはエミュレーターとブラウザーを用意する<br>画面操作テストの変更時は画面とブラウザーを用意する<br>API設計の生成変更は生成とツール単体を検証する<br>デモ商品の変更は実際の画面とAWSで確認する<br>構造規則のテストを変更するとそのスイートを起動する | [test_changed_consumer_plan_keeps_each_required_check](../../../packages/tools/tests/test_required_ci_plan.py#L347) |
| 文書だけを変更した場合も検証済みの計測と今回の受入結果を区別する。 | — | [test_document_only_plan_remeasures_acceptance_suite](../../../packages/tools/tests/test_required_ci_plan.py#L357) |
| 完了条件のCI成果物は適用ルールの値を示し、検証したコミットのソースにリンクする。 | — | [test_quality_document_links_selected_commit_and_live_policy](../../../packages/tools/tests/test_required_ci_plan.py#L376) |
| 各パッケージ自身のpytest計測ファイルを読み、実測した行と分岐の達成度で判定する。 | 両方向を通る単体テストの計測で行と分岐の基準を満たす<br>一方向しか通らない単体テストの計測を不合格にする | [test_package_gate_reads_own_suite_measurement](../../../packages/tools/tests/test_required_ci_plan.py#L412) |
| 単体テストを片方だけ変更したとき、比較元の他方の計測を再利用し合算結果に含める。 | — | [test_plan_preserves_untouched_suite_cache](../../../packages/tools/tests/test_required_ci_plan.py#L435) |
| 一方のLambdaの単体テストだけを更新すると、そのパッケージをCIの行列と計画に含める。 | エージェントの単体テスト変更はエージェントのジョブで検証する<br>モデルの単体テスト変更はモデルのジョブで検証する | [test_independent_lambda_package_job_matches_changed_suite](../../../packages/tools/tests/test_required_ci_plan.py#L477) |
| 新規ロックは全検査、バックエンドの推移的な依存更新は配布物の合成・監査を選ぶ。 | — | [test_cli_plans_a_transitive_backend_lock_update](../../../packages/tools/tests/test_required_ci_plan.py#L503) |
| 変更したテキストの符号化と改行が規約に一致するときだけ受け付ける。 | 日本語のUTF-8とLFを許可する<br>UTF-8のBOMを拒否する<br>UTF-8として読めないバイトを拒否する<br>途中のCRLFを拒否する<br>末尾の改行がない文書を拒否する<br>末尾に改行が二つある文書を拒否する | [test_text_encoding_and_terminator](../../../packages/tools/tests/test_required_ci_text.py#L65) |
| ステージ済みの不正な日本語名の文書を特定し、修正をステージしたら画像とともに許可する。 | — | [test_staged_text_uses_index_and_ignores_binary](../../../packages/tools/tests/test_required_ci_text.py#L70) |
| PR差分は未変更の既存違反を除外し、全体検査は既存違反も検出する。 | — | [test_pull_request_range_and_full_checkout](../../../packages/tools/tests/test_required_ci_text.py#L86) |
| 配備対象ブランチでは規約どおりの文書だけをステージしていても直接コミットを拒否する。 | mainでの直接コミットを拒否する<br>masterでの直接コミットを拒否する | [test_staged_protects_release_branches](../../../packages/tools/tests/test_required_ci_text.py#L115) |
| 独自の接続先を指定すると配布物を作り、その接続設定で合成または配備する。 | 合成ではモデルを配信しない<br>配備では指定した承認条件とモデルを使用する | [test_cdk_receives_packaged_app_and_bindings](../../../packages/tools/tests/test_required_delivery_operations.py#L55) |
| ビルドだけを選ぶとSPAとAPIとモデルの配布物を準備して終了する。 | — | [test_build_prepares_all_delivery_artifacts](../../../packages/tools/tests/test_required_delivery_operations.py#L74) |
| デモではDBを最新まで移行してから指定したループバックのポートでAPIを起動する。 | — | [test_demo_uses_local_port_after_migration](../../../packages/tools/tests/test_required_delivery_operations.py#L81) |
| 二拠点に全商品を一度ずつ公開し、再投入時は未公開に戻った一商品だけを再公開する。 | — | [test_seed_publishes_each_edition_and_reuses_existing_inventory](../../../packages/tools/tests/test_required_delivery_operations.py#L94) |
| 監査を実行すると合成で得たCSVの各指摘を成果物から読める。 | — | [test_audit_retains_the_generated_report](../../../packages/tools/tests/test_required_delivery_operations.py#L151) |
| 各レイヤーの実配布バージョンを監査し、途中で指摘があっても全件を調べて失敗する。 | 全レイヤーの監査成功を受け入れる<br>判定モデルの指摘を失敗として報告する | [test_audits_all_packaged_lambda_dependencies](../../../packages/tools/tests/test_required_delivery_operations.py#L175) |
| 別の階層のメタデータやパッケージ本体だけでは依存を識別できず、監査を失敗にする。 | — | [test_empty_layer_cannot_pass_dependency_audit](../../../packages/tools/tests/test_required_delivery_operations.py#L206) |
| 専用のエミュレーターが起動中に終了したらテストを開始せずプロセスを回収する。 | — | [test_emulator_startup_failure_stops_before_pytest](../../../packages/tools/tests/test_required_delivery_operations.py#L219) |
| 同期は件数だけを確認でき、反映時は同一メールの別人を区別し照合の失敗した属性を保存しない。 | — | [test_directory_sync_previews_then_confirms_each_subject](../../../packages/tools/tests/test_required_delivery_operations.py#L235) |
| 同期CLIは指定した環境と保存モードで照合し、運用者に処理の件数を表示する。 | 省略時は反映候補の件数を表示する<br>反映の指定時は保存件数を表示する | [test_directory_command_reports_preview_or_apply](../../../packages/tools/tests/test_required_delivery_operations.py#L289) |
| ヘルスチェックに成功すると隔離環境でpytestを起動し、失敗コードを返して専用資格情報を破棄する。 | — | [test_emulator_runs_selected_tests_then_removes_credentials](../../../packages/tools/tests/test_required_delivery_operations.py#L306) |
| 見本商品の仕様を更新すると各商品に日本語の操作とスキーマが揃い、廃止した仕様は消える。 | — | [test_sample_api_documents_follow_catalog_and_remove_retired_files](../../../packages/tools/tests/test_required_delivery_operations.py#L350) |
| 契約の生成を選ぶとAPIの操作とテーブルの日本語カラム定義をJSONで取得できる。 | — | [test_contracts_command_exports_openapi_and_column_names](../../../packages/tools/tests/test_required_delivery_operations.py#L372) |
| エミュレーターが認証情報を準備しない場合は待機を打ち切り、pytestを起動せず終了する。 | — | [test_emulator_timeout_cleans_up_without_running_pytest](../../../packages/tools/tests/test_required_delivery_operations.py#L386) |
| 初回登録の各ジョブを再実行しても、既存の管理者がいればCognitoの更新を行わない。 | 既存の管理者がいると招待メールを送信しない<br>既存の管理者がいるとグループを変更しない | [test_bootstrap_workflow_can_be_retried_without_changing_admins](../../../packages/tools/tests/test_required_delivery_operations.py#L414) |
| API配布物は移行とガイドを含み、固定依存から作る四つのLayerは再ビルドしても一致する。 | — | [test_backend_build_includes_migrations_and_reproducible_layers](../../../packages/tools/tests/test_required_delivery_packaging.py#L87) |
| パッケージ初期化・相対参照・移行資材を含め、他の関数専用のモジュールを除外する。 | — | [test_function_bundle_isolates_handler_imports](../../../packages/tools/tests/test_required_delivery_packaging.py#L153) |
| ビルドは判定資材を専用Layerに収め、生成関数の配布物にはサーバーとそのライセンスを同梱する。 | — | [test_model_package_pins_native_server_and_carries_its_license](../../../packages/tools/tests/test_required_delivery_packaging.py#L181) |
| 取得したコミットが固定版と異なる場合は生成サーバーを配布物に含めない。 | — | [test_model_package_rejects_unexpected_source_revision](../../../packages/tools/tests/test_required_delivery_packaging.py#L219) |
| 生成用の2モデルだけをS3へ送り、各モデルが同一版なら次の配備で再取得・再送信を省く。 | — | [test_model_publisher_reuses_identical_uploaded_version](../../../packages/tools/tests/test_required_delivery_packaging.py#L261) |
| ダウンロードした重みが公表済みチェックサムに一致しなければアップロードしない。 | — | [test_model_publisher_rejects_damaged_weights](../../../packages/tools/tests/test_required_delivery_packaging.py#L297) |
| 階層化された画面と補助モジュールを同じパスで配信し、画面CSSを共通CSSの後に置く。 | — | [test_screen_assets_preserve_nested_imports_and_style_order](../../../packages/tools/tests/test_required_delivery_packaging.py#L310) |
| SPAの設定・画面・ブラウザー実行環境を同じ配信元に配置し、再ビルドでは検証済み資材を使う。 | — | [test_frontend_build_serves_runtime_locally_and_reuses_verified_assets](../../../packages/tools/tests/test_required_delivery_packaging.py#L327) |
| 判定用の重み・トークナイザーを個別に照合し、どちらかが破損していればLayerを完成させない。 | 判定モデルの重みが固定ハッシュと異なる場合は配布を止める<br>トークナイザーだけが固定ハッシュと異なる場合も配布を止める | [test_decision_layer_rejects_each_damaged_input](../../../packages/tools/tests/test_required_delivery_packaging.py#L399) |
| 旧API向け配布物の画面集合が、要件から導いた全権限の組合せと一致する。 | — | [test_projected_screen_permissions](../../../packages/tools/tests/test_required_delivery_packaging.py#L414) |
| 実行予定の単体テストにJUnit結果がなければ、要件を未実行として不合格にする。 | — | [test_unexecuted_requirement_fails](../../../packages/tools/tests/test_requirement_evidence.py#L27) |
| 要件別MarkdownとJUnitの認証値を伏せ、curl・応答コード・照合IDは維持する。 | — | [test_evidence_masks_credentials](../../../packages/tools/tests/test_requirement_evidence.py#L36) |
| 同じ要件の一部の条件だけをスキップしても要件を合格にしない。 | — | [test_skipped_requirement_fails](../../../packages/tools/tests/test_requirement_evidence.py#L99) |
| ブラウザーの成功結果には対応する実画像を必要とし、画像を相対リンクから参照できる。 | — | [test_required_browser_capture](../../../packages/tools/tests/test_requirement_evidence.py#L116) |
| 差分対象外を成功から区別し、テスト未登録の要件と消えた関数を検知する。 | — | [test_scope_and_missing_definition](../../../packages/tools/tests/test_requirement_evidence.py#L164) |
| 収集エラーや破損したJUnitがあれば、取得済みの結果を残してCIを失敗させる。 | — | [test_junit_errors_survive_reporting](../../../packages/tools/tests/test_requirement_evidence.py#L183) |
| 収集した条件の一部だけが成功したJUnitでは、実行予定の要件を合格にしない。 | — | [test_missing_parameter_result_fails](../../../packages/tools/tests/test_requirement_evidence.py#L197) |
| 要件別レポートから検証時点のコミットにある日本語名の原本へ移動できる。 | — | [test_evidence_links_verified_requirement](../../../packages/tools/tests/test_requirement_evidence.py#L208) |
| 要件に指定した形式ケースだけを差分対象外でも掲載し、欠落・重複や二重実行時の失敗を隠さない。 | — | [test_requirement_uses_only_its_replay_case](../../../packages/tools/tests/test_requirement_evidence.py#L219) |
| 未知のドメインや二重登録を拒否し、補助関数や無関係な装飾子を再生先に数えない。 | — | [test_replay_catalogue_rejects_missing_and_duplicate_drivers](../../../packages/tools/tests/test_requirement_evidence.py#L291) |
| 同じ権限ケースの単体・結合を別々に記録し、片側だけの登録を拒否する。 | — | [test_cedar_evidence_requires_both_levels](../../../packages/tools/tests/test_requirement_evidence.py#L313) |
| 不正な受入テストの指定や構文エラーを記録し、同じソースにある他の関数も未確認とする。 | — | [test_invalid_and_unreadable_test_definitions_are_reported](../../../packages/tools/tests/test_requirement_evidence.py#L335) |
| 差分計画・再生・AWSの必須JUnitを取り違えず、欠落と成功時の実測値を証跡に残す。 | — | [test_required_junit_sources_at_cli](../../../packages/tools/tests/test_requirement_evidence.py#L354) |
| 今回収集できた一条件が成功しても、要件に指定した別の条件が消えたら未完了とする。 | — | [test_required_parameter_ids_survive_collection_changes](../../../packages/tools/tests/test_requirement_evidence.py#L400) |
| 同期と非同期の呼び出しを再送せず、認証情報を伏せたcurlと実測ステータスを対にする。 | — | [test_http_capture_pairs_each_response_with_its_request](../../../packages/tools/tests/test_requirement_evidence.py#L434) |
| 必須の受入層が実行対象から外れると、全件合格のゲートが失敗する。 | — | [test_complete_gate_rejects_excluded_suite](../../../packages/tools/tests/test_requirement_evidence.py#L464) |
| 同じ要件内の別テストでは受入条件を満たせず、指定テストごとの結果を証跡から引ける。 | — | [test_acceptance_targets_link_to_exact_results](../../../packages/tools/tests/test_requirement_evidence.py#L469) |
| 本文の定義を一度だけ掲載し、両方の一覧から日本語名の要件を開ける。 | — | [test_indexes_follow_sources](../../../packages/tools/tests/test_requirements.py#L29) |
| リポジトリの閲覧用MarkdownはPython正本から再生成し、直接編集を拒否する。 | — | [test_repository_markdown_follows_python_model](../../../packages/tools/tests/test_requirements.py#L51) |
| Python要件の出力先、固定ID、業務規則、観測点と検証先を宣言時に検査する。 | — | [test_python_model_rejects_incomplete_declarations](../../../packages/tools/tests/test_requirements.py#L95) |
| 条件または操作で未定義の用語を使うと、その用語を示して失敗する。 | — | [test_undefined_term_in_condition_or_result_fails](../../../packages/tools/tests/test_requirements.py#L123) |
| 標準名・別名の衝突と必須項目の欠落、同一キーの重複を検出する。 | — | [test_vocabulary_rejects_ambiguous_or_missing_names](../../../packages/tools/tests/test_requirements.py#L131) |
| 別々の要件で同じ用語を再定義すると失敗する。 | — | [test_duplicate_definition_fails](../../../packages/tools/tests/test_requirements.py#L154) |
| 見出しと異なるファイル名と、理由が空欄の要件をそれぞれ拒否する。 | — | [test_wrong_filename_and_empty_section_fail](../../../packages/tools/tests/test_requirements.py#L162) |
| 実際のPR相当の差分で編集・改名・テンプレートを除外し、新規要件だけを受け付ける。 | — | [test_feature_requires_added_requirement](../../../packages/tools/tests/test_requirements.py#L174) |
| 表題を直しても要件IDで索引を開け、開発規約と品質目標を別の一覧から参照できる。 | — | [test_stable_requirement_and_development_indexes](../../../packages/tools/tests/test_requirements.py#L210) |
| 既存の要件IDで受入条件を増やすと機能追加を記録でき、同じ条件の移動だけでは通らない。 | — | [test_existing_requirement_can_add_an_acceptance_condition](../../../packages/tools/tests/test_requirements.py#L251) |
| 全登録ルートの権限、親画面、認証手順、ガイド手順を掲載し、再生成すると同じ仕様書になる。 | — | [test_screen_specs_cover_registered_routes_and_guide_steps](../../../packages/tools/tests/test_screen_specs.py#L9) |
| 検索入力と検索結果、並列取得した本人情報と所属の対応を、それぞれの描画部品まで照合する。 | — | [test_screen_state_sources_and_components](../../../packages/tools/tests/test_screen_specs.py#L31) |
| 部署・プロジェクトの各画面で許可される操作と手動送信の条件を実装から区別する。 | — | [test_workspace_actions_and_manual_destinations](../../../packages/tools/tests/test_screen_usage.py#L12) |
| 共有部品が登録したハンドラーだけに呼び出し元の引数とクロージャーを引き継ぐ。 | — | [test_only_registered_callback_keeps_captured_arguments](../../../packages/tools/tests/test_screen_usage.py#L56) |
| 同一オリジンとの前方一致が正常復帰の必要条件である場合だけ経路を限定する。 | — | [test_manual_prefix_requires_unconditional_rejection](../../../packages/tools/tests/test_screen_usage.py#L75) |
| テーマ生成はCSSの文字列とコメントを除外し、入れ子の変数と代替値を取得する。 | — | [test_stylesheet_uses_only_variable_references](../../../packages/tools/tests/test_stylesheet.py#L6) |
| メール補完はドライランで保存せず、確認したsubだけのメールを更新し氏名を保持する。 | — | [test_sync_uses_verified_subject_and_preserves_names](../../../packages/tools/tests/test_sync_member_emails.py#L19) |
| 境界値を許容し、片方だけが基準未満なら表示上の丸めで合格にしない。 | — | [test_coverage_compares_exact_line_and_branch_counts](../../../packages/tools/tests/test_unit_coverage.py#L6) |
| 他スイートの結果で単体の未計測を補わず、未実行・分岐なし計測・下限未達を区別する。 | — | [test_gate_uses_only_the_packages_own_unit_run](../../../packages/tools/tests/test_unit_coverage.py#L17) |

### AWSエミュレーターE2E（17項目）

| 確認内容 | 条件別の確認内容 | テスト定義 |
| --- | --- | --- |
| AWS EmulatorのCognito利用者とシステムのトークンを発行し、HTTPS到達・拒否・秘密更新を確認する | — | [test_client_tokens_reach_https](../../../tests/e2e/aws/test_credential_tokens.py#L40) |
| HTTP境界値とLambdaの実行ログから、5xx・例外・タイムアウトだけを抽出する。 | — | [test_lambda_error_filter](../../../tests/e2e/aws/test_lambda_alerts.py#L12) |
| 5種類の障害の実ログをフィルタからSNS購読先まで照合し、識別子と原因を追跡する。 | — | [test_sns_error_delivery](../../../tests/e2e/aws/test_lambda_alerts.py#L39) |
| 合成したテンプレートから移行 Lambda を構築し、関数 ZIP と依存 Layer を登録できる | — | [test_deploy_migration_lambda](../../../tests/e2e/aws/test_migration_deployment.py#L29) |
| 配布する関数 ZIP と依存 Layer の組み合わせで移行処理が DSQL 方言で全リビジョンを適用し、再実行できる | — | [test_run_packaged_migration_on_postgresql](../../../tests/e2e/aws/test_migration_deployment.py#L84) |
| 配備用コードとLayerだけでモデルを読み込み、外部パッケージの読み込み元を確認する。 | 判定用の依存からネイティブ推論ライブラリを読み込む<br>生成用の依存からモデル取得用SDKを読み込む | [test_model_imports_from_deployment_packages](../../../tests/e2e/aws/test_model_packages.py#L31) |
| 配備用コードとLayerだけでワーカーを読み込み、同梱ガイドを使って回答を生成できる。 | — | [test_agent_imports_from_worker_deployment_package](../../../tests/e2e/aws/test_model_packages.py#L85) |
| Cognitoで識別した2人が画面で承認し、在庫照会・取消・監査まで進める | — | [test_cognito_browser](../../../tests/e2e/aws/test_portal.py#L185) |
| 承認した呼び出しを接続先へ転送し、権限取消後は遮断する | 検証環境の在庫を照会する<br>本番環境の在庫を照会する<br>利用者がLambdaへ接続する<br>システムがLambdaへ接続する<br>利用者がHTTPS先へ接続する | [test_approved_calls_reach_upstream](../../../tests/e2e/aws/test_portal.py#L237) |
| 6種類を個別に登録・公開・承認して実行し、HTTPSの受信・業務応答・監査記録を照合する | — | [test_marketplace_contracts](../../../tests/e2e/aws/test_portal.py#L417) |
| 承認済みのHTTPS接続先が停止したとき、502と監査・アクセスログを同じIDで追跡できる | — | [test_upstream_unavailable](../../../tests/e2e/aws/test_portal.py#L488) |
| AWS Emulatorで氏名付き招待と本人編集を行い、Cognitoの識別子とトークンが継続して使える。 | — | [test_cognito_member_lifecycle](../../../tests/e2e/aws/test_portal.py#L557) |
| 構築したS3・API Gateway・Lambdaのタグを取得し、在庫APIが商品を返す | — | [test_deployed_resources](../../../tests/e2e/aws/test_resources.py#L16) |
| DSQLクラスターが削除保護付きで稼働状態になる | — | [test_create_dsql_cluster](../../../tests/e2e/aws/test_resources.py#L83) |
| 公開時にOpenAPI仕様の世代をS3に個別保存する | — | [test_openapi_archive_versions](../../../tests/e2e/aws/test_resources.py#L102) |
| 登録済みのLambda配布ZIPをCPythonで実行し、全商品のヘルスチェックと業務応答を検証する。 | — | [test_packaged_sample_products](../../../tests/e2e/aws/test_resources.py#L119) |
| EmulatorのCognitoと共有・本人キーでHTTPS接続先を呼び、別人・範囲外・失効を拒否する | — | [test_scoped_keys_reach_https](../../../tests/e2e/aws/test_scoped_keys.py#L62) |
