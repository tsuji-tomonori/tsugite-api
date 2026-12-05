<!-- task docs:quotas で生成 -->

# AWSサービスのクォータ

対象リージョンは `ap-northeast-1`。値はAWS公式ドキュメントの既定値です。アカウントに適用された個別の緩和値や現在の使用量は含みません。

合成済みCloudFormationのリソースとIAMポリシーの許可操作を対象とします。カスタムリソースもスタックのリソース数に含みます。

## ApiGatewayV2

構成上の根拠　AWS::ApiGatewayV2::Api、AWS::ApiGatewayV2::Authorizer、AWS::ApiGatewayV2::Integration、AWS::ApiGatewayV2::Route、AWS::ApiGatewayV2::Stage、IAM操作（execute-api）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| ポータルと商品APIごとのルート追加 | [Routes per API](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html) | 300 | 可 |
| バックエンドの応答を待てる時間 | [Maximum integration timeout](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html) | 30 seconds | 不可 |
| OpenAPI登録や商品API転送の入口サイズ | [Payload size](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-quotas.html) | 10 MB | 不可 |
| 同一アカウント・リージョンのAPIが共有する毎秒リクエスト数 | [Throttle rate](https://docs.aws.amazon.com/general/latest/gr/apigateway.html) | 10,000 | 可 |

## CloudFormation

構成上の根拠　AWS::CloudFormation::CustomResource、スタック全体（135リソース）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| CDKスタックに追加できるリソース数 | [Resources](https://docs.aws.amazon.com/AWSCloudFormation/latest/UserGuide/cloudformation-limits.html) | 500 resources | 公式表に欄なし |

## CloudFront

構成上の根拠　AWS::CloudFront::Distribution、AWS::CloudFront::OriginAccessControl、IAM操作（cloudfront）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 静的画面とAPIのパス別振り分け | [Cache behaviors per distribution](https://docs.aws.amazon.com/general/latest/gr/cf_region.html) | Each supported Region: 75 | 可 |
| 画面配信とAPI通信が共有する入口のピーク負荷 | [Requests per second per distribution](https://docs.aws.amazon.com/general/latest/gr/cf_region.html) | Each supported Region: 250,000 | 可 |

## CloudWatch

構成上の根拠　AWS::CloudWatch::Alarm

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 障害通知の監視アラームを配備・更新する速度 | [Rate of PutMetricAlarm requests](https://docs.aws.amazon.com/general/latest/gr/cw_region.html) | Each supported Region: 3 per second | 可 |

## Cognito

構成上の根拠　AWS::Cognito::UserPool、AWS::Cognito::UserPoolClient、AWS::Cognito::UserPoolDomain、AWS::Cognito::UserPoolGroup、AWS::Cognito::UserPoolResourceServer、IAM操作（cognito-idp）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| プロジェクト・環境用のアプリクライアント追加 | [Apps per user pool](https://docs.aws.amazon.com/general/latest/gr/cognito.html) | Each supported Region: 1,000 | 可 |
| ログインと認証チャレンジが集中する場合 | [Rate of UserAuthentication requests](https://docs.aws.amazon.com/general/latest/gr/cognito.html) | Each supported Region: 120 per second | 可 |
| 無人実行のトークン発行が集中する場合 | [Rate of ClientAuthentication requests per account](https://docs.aws.amazon.com/general/latest/gr/cognito.html) | Each supported Region: 150 per second | 不可 |

## DSQL

構成上の根拠　AWS::DSQL::Cluster、IAM操作（dsql）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| バックエンドとワーカーが共有するDB接続数 | [Maximum connections per cluster](https://docs.aws.amazon.com/aurora-dsql/latest/userguide/CHAP_quotas.html) | 10,000 connections | 可 |
| Lambdaの同時起動で新規接続が集中する速度 | [Maximum connection rate per cluster](https://docs.aws.amazon.com/aurora-dsql/latest/userguide/CHAP_quotas.html) | 100 connections per second | 不可 |
| 一括更新とマイグレーションの分割単位 | [Maximum size of all data modified in a write transaction](https://docs.aws.amazon.com/aurora-dsql/latest/userguide/CHAP_quotas.html) | 10 MiB | 不可 |
| 承認履歴や関連行を一括更新できる件数 | [Maximum number of table rows that can be mutated in a transaction block](https://docs.aws.amazon.com/aurora-dsql/latest/userguide/CHAP_quotas.html) | 3,000 rows per transaction. See Aurora DSQL considerations for PostgreSQL compatibility. | 不可 |
| 集計やマイグレーションが接続を占有できる時間 | [Maximum transaction time](https://docs.aws.amazon.com/aurora-dsql/latest/userguide/CHAP_quotas.html) | 5 minutes | 不可 |

## DynamoDB

構成上の根拠　AWS::DynamoDB::Table、IAM操作（dynamodb）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| チャットジョブの照会が集中する場合 | [Table-level read throughput limit](https://docs.aws.amazon.com/general/latest/gr/ddb.html) | Each supported Region: 40,000 | 可 |
| チャットジョブの登録と状態更新が集中する場合 | [Table-level write throughput limit](https://docs.aws.amazon.com/general/latest/gr/ddb.html) | Each supported Region: 40,000 | 可 |

## IAM

構成上の根拠　AWS::IAM::Policy、AWS::IAM::Role

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| Lambda実行とログ配送に必要な専用ロールの追加 | [Roles per account](https://docs.aws.amazon.com/general/latest/gr/iam-service.html) | Each supported Region: 1,000 | 可 |

## KMS

構成上の根拠　IAM操作（kms）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 暗号化したSNS通知等が共有する対称鍵の呼び出し枠 | [Cryptographic operations (symmetric) request rate](https://docs.aws.amazon.com/general/latest/gr/kms.html) | 20,000 per second | 可 |

## KinesisFirehose

構成上の根拠　AWS::KinesisFirehose::DeliveryStream、IAM操作（firehose）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 障害が集中した際のログ転送要求数（毎秒） | [Rate of Put requests](https://docs.aws.amazon.com/general/latest/gr/fh.html) | 1,000 | 可 |
| ログ配送ストリームへの入力帯域（MiB/秒） | [Rate of data](https://docs.aws.amazon.com/general/latest/gr/fh.html) | 1 | 可 |

## Lambda

構成上の根拠　AWS::Lambda::Alias、AWS::Lambda::EventInvokeConfig、AWS::Lambda::Function、AWS::Lambda::LayerVersion、AWS::Lambda::Permission、AWS::Lambda::Version、IAM操作（lambda）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 認可・API・チャット・通知の並列実行が共有する枠 | [Concurrent executions](https://docs.aws.amazon.com/general/latest/gr/lambda-service.html) | Each supported Region: 1,000 Count | 可 |
| APIの同期呼び出しで入出力できるサイズ | [Synchronous payload](https://docs.aws.amazon.com/general/latest/gr/lambda-service.html) | Each supported Region: 6 Megabytes | 不可 |
| 共通依存とログを配布する各関数のレイヤー数 | [Function layers](https://docs.aws.amazon.com/general/latest/gr/lambda-service.html) | Each supported Region: 5 | 不可 |
| 旧バージョンを含む配備資産の総容量 | [Function and layer storage](https://docs.aws.amazon.com/general/latest/gr/lambda-service.html) | Each supported Region: 300 Gigabytes | 可 |

## Logs

構成上の根拠　AWS::Logs::LogGroup、AWS::Logs::SubscriptionFilter、IAM操作（logs）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 共通ロググループから障害通知への配送経路追加 | [Subscription filters per log group](https://docs.aws.amazon.com/general/latest/gr/cwl_region.html) | Each supported Region: 5 | 不可 |
| API・全関数のログ取り込みが集中する場合 | [PutLogEvents throttle limit in transactions per second](https://docs.aws.amazon.com/general/latest/gr/cwl_region.html) | Each supported Region: 5,000 per second | 可 |

## S3

構成上の根拠　AWS::S3::Bucket、AWS::S3::BucketPolicy、IAM操作（s3）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 静的サイト、仕様書、障害ログ用のバケット追加 | [General purpose buckets](https://docs.aws.amazon.com/general/latest/gr/s3.html) | Each Account: 10,000 | 可 |
| CloudFrontやログ配送元へのアクセス許可追加 | [Bucket policy](https://docs.aws.amazon.com/general/latest/gr/s3.html) | Each Account: 20 Kilobytes | 不可 |

## SNS

構成上の根拠　AWS::SNS::Subscription、AWS::SNS::Topic、AWS::SNS::TopicPolicy、IAM操作（sns）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| まとめた障害メールをPublishする際の本文サイズ | [Message size](https://docs.aws.amazon.com/general/latest/gr/sns.html) | The default maximum message size is 262,144 bytes (256 KiB). You can increase the maximum message size up to 1,048,576 bytes (1 MiB) by setting the topic's MaximumMessageSize attribute. For more information, see Publishing large messages with Amazon SNS. To publish messages larger than 1 MiB, you can use the Amazon SNS Extended Client Libraries. The maximum payload size is 2 GB. | 公式表に欄なし |
| 同じ購読先へ障害メールが集中した場合 | [Delivery rate for email messages](https://docs.aws.amazon.com/general/latest/gr/sns.html) | 10 messages per second per email or email-json subscription. This is a hard limit and can't be increased. | 公式表に欄なし |

## SSM

構成上の根拠　AWS::SSM::Parameter、IAM操作（ssm）

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| 接続先などをパラメーターに保存する際の値サイズ | [Maximum size for parameter value](https://docs.aws.amazon.com/general/latest/gr/ssm.html) | Standard parameter: 4 KB Advanced parameter: 8 KB ¹ | 公式表に欄なし |
| プロジェクト・環境ごとに保持する設定数 | [Maximum number of parameters](https://docs.aws.amazon.com/general/latest/gr/ssm.html) | Standard parameters: 10,000 Advanced parameters: 100,000 ¹ | 公式表に欄なし |

## SecretsManager

構成上の根拠　AWS::SecretsManager::Secret

| 考慮する場面 | 公式Quota名 | 既定値 | 引き上げ |
| --- | --- | --- | --- |
| オリジン確認用シークレットなどの読み出し頻度 | [Rate of GetSecretValue API requests](https://docs.aws.amazon.com/general/latest/gr/asm.html) | Each supported Region: 10,000 per second | 不可 |
