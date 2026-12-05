"""利用するサービスごとに、照合する公式表の行と継手APIでの用途を定義する。"""

PAGES = (
    (
        "Lambda",
        "general/latest/gr/lambda-service.html",
        {
            "Concurrent executions": "認可・API・チャット・通知の並列実行が共有する枠",
            "Synchronous payload": "APIの同期呼び出しで入出力できるサイズ",
            "Function layers": "共通依存とログを配布する各関数のレイヤー数",
            "Function and layer storage": "旧バージョンを含む配備資産の総容量",
        },
    ),
    (
        "DSQL",
        "aurora-dsql/latest/userguide/CHAP_quotas.html",
        {
            "Maximum connections per cluster": "バックエンドとワーカーが共有するDB接続数",
            "Maximum connection rate per cluster": "Lambdaの同時起動で新規接続が集中する速度",
            "Maximum size of all data modified in a write transaction": "一括更新とマイグレーションの分割単位",
            "Maximum number of table rows that can be mutated in a transaction block": "承認履歴や関連行を一括更新できる件数",
            "Maximum transaction time": "集計やマイグレーションが接続を占有できる時間",
        },
    ),
    (
        "ApiGatewayV2",
        "apigateway/latest/developerguide/http-api-quotas.html",
        {
            "Routes per API": "ポータルと商品APIごとのルート追加",
            "Maximum integration timeout": "バックエンドの応答を待てる時間",
            "Payload size": "OpenAPI登録や商品API転送の入口サイズ",
        },
    ),
    (
        "CloudFront",
        "general/latest/gr/cf_region.html",
        {
            "Cache behaviors per distribution": "静的画面とAPIのパス別振り分け",
            "Requests per second per distribution": "画面配信とAPI通信が共有する入口のピーク負荷",
        },
    ),
    (
        "Cognito",
        "general/latest/gr/cognito.html",
        {
            "Apps per user pool": "プロジェクト・環境用のアプリクライアント追加",
            "Rate of UserAuthentication requests": "ログインと認証チャレンジが集中する場合",
            "Rate of ClientAuthentication requests per account": "無人実行のトークン発行が集中する場合",
        },
    ),
    (
        "DynamoDB",
        "general/latest/gr/ddb.html",
        {
            "Table-level read throughput limit": "チャットジョブの照会が集中する場合",
            "Table-level write throughput limit": "チャットジョブの登録と状態更新が集中する場合",
        },
    ),
    (
        "IAM",
        "general/latest/gr/iam-service.html",
        {
            "Roles per account": "Lambda実行とログ配送に必要な専用ロールの追加",
        },
    ),
    (
        "SSM",
        "general/latest/gr/ssm.html",
        {
            "Maximum size for parameter value": "接続先などをパラメーターに保存する際の値サイズ",
            "Maximum number of parameters": "プロジェクト・環境ごとに保持する設定数",
        },
    ),
    (
        "KinesisFirehose",
        "general/latest/gr/fh.html",
        {
            "Rate of Put requests": "障害が集中した際のログ転送要求数（毎秒）",
            "Rate of data": "ログ配送ストリームへの入力帯域（MiB/秒）",
        },
    ),
    (
        "SNS",
        "general/latest/gr/sns.html",
        {
            "Message size": "まとめた障害メールをPublishする際の本文サイズ",
            "Delivery rate for email messages": "同じ購読先へ障害メールが集中した場合",
        },
    ),
    (
        "S3",
        "general/latest/gr/s3.html",
        {
            "General purpose buckets": "静的サイト、仕様書、障害ログ用のバケット追加",
            "Bucket policy": "CloudFrontやログ配送元へのアクセス許可追加",
        },
    ),
    (
        "Logs",
        "general/latest/gr/cwl_region.html",
        {
            "Subscription filters per log group": "共通ロググループから障害通知への配送経路追加",
            "PutLogEvents throttle limit in transactions per second": "API・全関数のログ取り込みが集中する場合",
        },
    ),
    (
        "CloudWatch",
        "general/latest/gr/cw_region.html",
        {
            "Rate of PutMetricAlarm requests": "障害通知の監視アラームを配備・更新する速度",
        },
    ),
    (
        "SecretsManager",
        "general/latest/gr/asm.html",
        {
            "Rate of GetSecretValue API requests": "オリジン確認用シークレットなどの読み出し頻度",
        },
    ),
    (
        "CloudFormation",
        "AWSCloudFormation/latest/UserGuide/cloudformation-limits.html",
        {
            "Resources": "CDKスタックに追加できるリソース数",
        },
    ),
    (
        "KMS",
        "general/latest/gr/kms.html",
        {
            "Cryptographic operations (symmetric) request rate": "暗号化したSNS通知等が共有する対称鍵の呼び出し枠",
        },
    ),
    (
        "ApiGatewayV2",
        "general/latest/gr/apigateway.html",
        {
            "Throttle rate": "同一アカウント・リージョンのAPIが共有する毎秒リクエスト数",
        },
    ),
)
