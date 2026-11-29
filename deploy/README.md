<!-- task docs:entrypoints で生成 -->

# 配備の初回設定

1. 配備先のアカウントとリージョンで CDK をブートストラップし、[OIDC スタック](aws/github-actions-oidc.yml)を作成します。既存の OIDC プロバイダーを共有する場合は作成オプションを無効にします。
2. GitHub の Settings → Environments で下表の環境を作成し、配備ブランチを main に制限します。配備先リージョンと OIDC スタックが出力するロール ARN を登録します。
3. 初回配備後、OIDC スタックの管理者登録用パラメーターにユーザープール ID を設定します。初代管理者のメールアドレスを登録し、[管理者の招待](../.github/workflows/bootstrap-admin.yml)を実行します。
4. 配備後の検証には一般権限の専用ユーザーを招待し、初回ログインでパスワード変更と MFA 登録を済ませます。検証用環境に接続先 URL、ユーザーの sub、ログイン名、変更後のパスワード、TOTP 設定キーを登録します。

| GitHub Environment | Variables | Secrets | 設定を使うワークフロー |
| --- | --- | --- | --- |
| `cloudfront-e2e` | `E2E_GATEWAY_ENDPOINT`、`E2E_PORTAL_URL`、`E2E_SUBJECT` | `E2E_PASSWORD`、`E2E_TOTP_SEED`、`E2E_USERNAME` | [CloudFront portal E2E](../.github/workflows/deployed-e2e.yml)、[Deploy to AWS](../.github/workflows/deploy.yml) |
| `evidence-publish` | `EVIDENCE_APP_CLIENT_ID` | `EVIDENCE_APP_PRIVATE_KEY` | [Publish requirement evidence](../.github/workflows/evidence.yml) |
| `main` | `AWS_DEPLOY_ROLE_ARN`、`AWS_REGION` | `BOOTSTRAP_ADMIN_EMAIL` | [Create initial administrator](../.github/workflows/bootstrap-admin.yml)、[Deploy to AWS](../.github/workflows/deploy.yml) |
