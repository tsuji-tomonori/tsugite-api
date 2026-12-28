<!-- task docs:entrypoints で生成 -->

# 配備の初回設定

1. 配備先のアカウントとリージョンで CDK をブートストラップし、[OIDC スタック](aws/github-actions-oidc.yml)を作成します。既存の OIDC プロバイダーを共有する場合は作成オプションを無効にします。
2. GitHub の Settings → Environments で下表の環境を作成し、配備ブランチを main に制限します。配備先リージョンと OIDC スタックが出力するロール ARN を登録します。
3. 初回配備後、OIDC スタックの管理者登録用パラメーターにユーザープール ID を設定します。初代管理者のメールアドレスを登録し、[管理者の招待](../.github/workflows/bootstrap-admin.yml)を実行します。
4. 配備後の検証には一般権限の専用ユーザーを招待し、初回ログインでパスワード変更と MFA 登録を済ませます。検証用環境に接続先 URL、ユーザーの sub、ログイン名、変更後のパスワード、TOTP 設定キーを登録します。

| GitHub Environment | Variables | Secrets | 設定を使うワークフロー |
| --- | --- | --- | --- |
| `cloudfront-e2e` | `E2E_GATEWAY_ENDPOINT`、`E2E_PORTAL_URL`、`E2E_SUBJECT` | `E2E_PASSWORD`、`E2E_TOTP_SEED`、`E2E_USERNAME` | [CloudFront portal E2E](../.github/workflows/deployed-e2e.yml)、[Deploy to AWS](../.github/workflows/deploy.yml)、[Guide videos](../.github/workflows/guide-videos.yml) |
| `evidence-publish` | `EVIDENCE_APP_CLIENT_ID` | `EVIDENCE_APP_PRIVATE_KEY` | [Publish requirement evidence](../.github/workflows/evidence.yml) |
| `guide-packages` | — | `GUIDE_PACKAGE_DISPATCH_KEY` | [Guide videos](../.github/workflows/guide-videos.yml) |
| `main` | `AWS_DEPLOY_ROLE_ARN`、`AWS_REGION`、`GUIDE_PACKAGE_REPOSITORY_ID` | `BOOTSTRAP_ADMIN_EMAIL` | [Create initial administrator](../.github/workflows/bootstrap-admin.yml)、[Deploy to AWS](../.github/workflows/deploy.yml)、[Guide videos](../.github/workflows/guide-videos.yml) |
| `recovery-drill` | `RECOVERY_DRILL_ACCOUNT_ID`、`RECOVERY_DRILL_ALIAS_ARN`、`RECOVERY_DRILL_BACKUP_VAULT`、`RECOVERY_DRILL_RESTORE_ROLE_ARN`、`RECOVERY_DRILL_ROLE_ARN`、`RECOVERY_DRILL_SOURCE_CLUSTER_ARN`、`RECOVERY_PRODUCTION_ACCOUNT_ID` | — | [復旧演習](../.github/workflows/recovery-drill.yml) |

[運用計測と復旧演習の計画](../docs/generated/operation-verification-plan.md)で、試行の条件、中止と撤収の基準を確認します。

## 操作動画の保存先

1. 同じ所有者の非公開リポジトリ `tsugite-api-videos` に、[保存用の定義](aws/guide-package.yml)を `main` の `.github/workflows/package.yml` として置きます。発行元を公開すると保存を拒否します。閲覧者は全役割の映像を取得できる人に限定します。
2. 保存先の数値リポジトリ ID を配備側の `main` 環境の `GUIDE_PACKAGE_REPOSITORY_ID` に設定します。CDK が保存側の main と指定ワークフローだけを信頼する読み取り専用のロールを作成し、取得時には対象コミットに絞った15分のセッションを使います。
3. 保存先に専用の書き込み可能なデプロイキーを登録します。秘密鍵は配備側の main ブランチ限定の環境 `guide-packages` の `GUIDE_PACKAGE_DISPATCH_KEY` に登録します。鍵を交換するときは新しい鍵での往復を確認してから旧鍵を削除します。
4. `Guide videos` の `package` で保存依頼と同じコミットを指す完了通知を確認します。依頼には動画・署名付きURL・認証情報を含めません。保存定義の変更時は両方のファイルを一致させてください。失敗時には両方の実行記録を確認し、主ブランチと発行版が変わっていなければ失敗したジョブを再実行します。

## 範囲別設定の段階配備

1. `deploy/config/scope-compatibility.toml` を空のまま保ち、新しい設定を読み取り・強制できる互換版を先に配備します。基盤だけの版からは有効化できません。
2. `scoped-write-v1` と、backend / api-auth の CloudFormation 管理の live 版、公開元コミット、同一の配備コミットで正式検証と配備E2Eが成功したことを照合します。その実測値だけを下限として登録し、次の配備で新しい設定の保存を有効にします。
3. 切戻しは従来どおり一度に一関数です。各互換下限の削除、引下げ、同番号のコミット差し替えは禁止します。有効化前の互換版に戻した場合は既存設定を読み取り・強制し、新しい設定の保存は止まります。

## 復旧演習の手動実行

1. 本番と別の東京リージョンのアカウントに、合成データを入れた演習先を準備します。`recovery-drill` 環境は main のみに制限し、OIDC の信頼条件を同じリポジトリと環境に限定します。演習ロールには指定のLambdaエイリアス更新、指定保管庫の復旧点の参照・復元、演習用AWS Backupサービスロールだけの引渡しを許可します。
2. 月額上限から当月の通常利用見込み（未請求分・共有分・税を含む）を引いた残予算、演習と後片付けの見積もり、予備費を用意します。費用は1円単位で、残予算は切り下げ、見積もり・予備費は切り上げます。
3. GitHub の Actions → 復旧演習 → Run workflow で main と `preflight` を選ぶと、入力と認証先を事前確認できます。
4. 両シナリオで `RECOVERY_DRILL_SOURCE_CLUSTER_ARN` を指定します。[合成データの記録例](../docs/examples/recovery-record.json)に沿い、演習行だけを主キー順、監査は時刻とID順で採取します。before は移行前、point は移行後のバックアップ時点、last は障害直前です。各時点でアプリ・Alembicの版、最終確定時刻、公開商品と承認済み権限の検索結果、S3の版IDと取得内容のダイジェストを別途読み取ります。例は028から029への移行です。観測世代を設定してから復旧点を作り、その後に別の転送を確定します。
5. `release-rollback` は、演習ポータルが使う `recovery-drill` エイリアスを障害版に設定してから、正常版の番号を target に入力します。 `logical-restore` は、合成データのある演習用DSQLクラスターを事前にバックアップし、保管庫の復旧点ARNを target に入力します。どちらも実行確認欄を選んで起動します。
6. 実行結果のサマリーでエイリアス切替または復元ジョブを確認します。論理復元では新しいクラスターと対応するS3仕様版を隔離先で接続します。確定済みの申請・承認・利用権・監査履歴、認証・検索・承認・商品転送の再開を確認し、障害時刻、最後に回復できた確定更新の時刻、業務再開時刻、費用を #298 に記録します。
7. 実行の成果物 recovery-action と同じSHA・実行IDで、実際の接続先と再開前の行を restored に記録します。復元時は point、切り戻し時は last の確定行を保持し、失った差分のキーと理由を記録します。合成ユーザーでログイン、検索、別プロジェクトの拒否、新規申請、単段の承認、転送、取消、再転送拒否を順に確認します。別接続で新規の利用権とその申請・承認・取消の監査を読み、write に記録します。時刻はすべてUTCで記入します。
8. 復元待機が終了しても、AWS Backup のジョブは継続する場合があります。サマリーにあるジョブIDを追跡し、復旧結果の記録後に演習資材を片付けます。実費・撤収時刻・残存資材・一時権限の解除を記入します。
9. リポジトリのルートで `python3 -m packages.tools.operations.recovery_evidence recovery-action.json recovery-record.json` を実行します。操作記録の出所と手動採取の内容は確認者が照合し、匿名化した結果と権限制限した原本の参照を #298 と #514 で共用します。認証情報や本番の値、アカウントIDを公開しません。演習目標の超過は within_goal が false になります。予行には [操作例](../docs/examples/recovery-action.json)と記録例を使います。example が付いた記録は実測に数えません。
