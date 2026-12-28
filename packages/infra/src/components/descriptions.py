"""合成時にリソースの用途を記録する。補助リソースには親の処理と担当する役割を記す。"""

PURPOSES = {
    "Portal-GuidePackageReader": "非公開パッケージの保存処理に発行済みの操作動画の読み取りだけを許可する",
    "Portal-GuideVideos": "配備後試験に合格した操作動画と字幕・索引を非公開で保管する",
    "Ops-Topic": "運用担当者へLambda障害を配信する",
    "Ops-Topic-Policy": "通知通信にTLSを必須とする",
    "Ops-Recipient": "設定したメールアドレスで障害を購読する",
    "Ops-Buffer": "障害ログの配信バッチを一時保管する",
    "Ops-Delivery": "配信ストリームに一時保管を許可する",
    "Ops-Stream": "CloudWatch Logsから抽出した障害をまとめる",
    "Ops-LogsWriter": "ログサービスに障害の転送を許可する",
    "Ops-FunctionLogs": "全関数の構造化ログを集約する",
    "Ops-Publisher": "運用通知にバッチの読み取りとSNS配信を許可する",
    "Ops-BatchMail": "障害ログをS3ファイルごとに整形してメールで送る",
    "Ops-SetupRole": "障害バケットのイベント通知設定を配備する",
    "Ops-MailLogs": "通知処理の診断ログを再通知せずに保存する",
    "Ops-MailFailures": "通知処理の失敗を業務ログとは独立に検知する",
    "Ops-Buffer-Notifications": "errors/に作成されたファイルを通知関数に渡す",
    "Bindings-PortalSettings": "認証先、プロジェクト、環境別の接続先を実行時に読み出す",
    "Bindings-SampleGateway": "ポータルからIAM署名されたサンプル商品のHTTPリクエストを受け付ける",
    "Bindings-SampleGateway-DefaultStage": "サンプル提供元のルートを公開し、アクセスログを記録する",
    "Bindings-SampleAccessLog": "サンプル提供元で受けたリクエストの経路と結果を追跡する",
    "Bindings-Sample": "試用環境でサンプル商品のAPIを実行する",
    "Bindings-StagingSample": "準本番環境でサンプル商品のAPIを実行する",
    "Bindings-ProductionSample": "本番環境でサンプル商品のAPIを実行する",
    "Chat-Decision": "問い合わせの意図を判定する",
    "Chat-DecisionDependencies": "判定モデルに必要な推論ライブラリを配布する",
    "Chat-DecisionWeights": "問い合わせの判定に使う学習済みの重みを配布する",
    "Chat-Generate": "検索結果をもとにチャットの回答を生成する",
    "Chat-Jobs": "非同期のチャット処理の進捗と回答を期限付きで保存する",
    "Chat-SdkDependencies": "ツール選択と回答生成の関数で共通の依存パッケージを読み込む",
    "Chat-Tool": "問い合わせに適したツールを選ぶ",
    "Chat-Worker": "チャット要求を非同期で処理し、判定・ツール選択・回答生成を呼び分ける",
    "Database": "カタログの商品、申請、利用権を永続化する",
    "Database-Migration": "配備するアプリに合わせてデータベースのスキーマを更新する",
    "Database-Schema": "スタック更新時にスキーマの変更を検出して移行を開始する",
    "Database-SchemaProvider-framework-onEvent": "CloudFormationの要求を移行関数に渡し、結果を返す",
    "Gateway": "ポータルからの画面操作と商品APIの呼び出しを受け付ける",
    "Gateway-DefaultStage": "ポータルのHTTPルートを公開し、アクセスログを記録する",
    "Gateway-HttpAccessLog": "HTTPリクエストの経路、ステータス、呼び出し主体を追跡する",
    "Gateway-ProjectAccess": "商品APIの呼び出し前にプロジェクトの利用権を確認する",
    "Identities": "ポータル利用者の認証情報と多要素認証を管理する",
    "Identities-Auditors": "監査を担当する利用者を識別する",
    "Identities-PortalAdmins": "ポータル管理者を識別する",
    "Identities-HubScope": "商品APIの呼び出しに使用するOAuthスコープを定義する",
    "Identities-Login": "ログインとトークン発行に使うCognitoのエンドポイントを提供する",
    "Identities-WebClient": "ポータルで利用者のログインと認可コードの交換を行う",
    "Portal": "ポータルの画面とAPIを同じHTTPS入口から配信する",
    "Portal-Origin1-S3OriginAccessControl": "CloudFrontから非公開の画面配信用バケットへの読み取りを認証する",
    "Portal-Web": "ポータルのHTML、スタイル、スクリプトを非公開で保管する",
    "Portal-WebFiles-AwsCliLayer": "画面ファイルの配備処理でS3への同期コマンドを実行する",
    "Portal-WebFiles-CustomResource-512MiB": "画面ファイルをS3に反映し、CloudFrontのキャッシュを更新する",
    "CDKBucketDeployment512MiB": "ポータルの配布物をS3に同期する",
    "CDKMetadata": "スタックが使用するCDK構成の統計を報告する",
    "Runtime-Access": "商品APIの認証情報と利用権を検査する",
    "Runtime-Api": "ポータルの業務処理と承認済みの商品APIの呼び出しを実行する",
    "Runtime-Logging": "各アプリケーション関数に共通ログのライブラリを配布する",
    "Runtime-Dependencies": "バックエンド、認可、移行、チャットワーカーの共通依存を配布する",
    "Runtime-OriginKey": "CloudFrontを通ったAPIリクエストを識別するための共有値を保管する",
    "Runtime-RuntimeRole": "ポータルの業務処理に必要なデータと接続先へのアクセスを許可する",
    "Runtime-Specifications": "API商品のOpenAPI定義とその版を保管する",
    "Runtime-TokenSigner": "ポータルが発行するトークンの署名鍵を保管する",
}

# CDKが親の処理に付随して作成するリソースの用途。
SUPPORT = {
    "AWS::IAM::Role": "ための実行権限をサービスに付与する",
    "AWS::IAM::Policy": "ために許可する操作と対象リソースを限定する",
    "AWS::Lambda::Version": "ための関数コードと設定を固定し、切り戻し先を保持する",
    "AWS::Lambda::Alias": "ときの呼び出し先を選択した公開版に固定する",
    "AWS::Lambda::EventInvokeConfig": "ときの非同期イベントの有効期限と再試行回数を制御する",
    "AWS::Logs::LogGroup": "ときの実行ログを保存し、失敗の原因を追跡する",
    "AWS::S3::BucketPolicy": "ためのバケットへのアクセス条件を強制する",
}


def resource_description(name: str, kind: str) -> str:
    """スタック名を除いた構成名から用途を解決し、未定義の構成は合成時に知らせる。"""
    if kind == "AWS::Logs::SubscriptionFilter":
        return "Lambdaの障害イベントだけを配信ストリームに転送する。"
    if name.startswith("S3NotificationSetup"):
        return "S3の通知先を配備時に設定する。"
    if kind == "AWS::Lambda::Permission" and name.startswith("Ops-Buffer-"):
        return "障害ログを保存したS3バケットからの通知関数の起動を許可する。"
    if name in PURPOSES:
        return PURPOSES[name] + "。"
    for prefix, action in (
        ("Identities-Machine-", "のアプリがクライアント認証で商品APIを呼び出せるようにする"),
        ("Identities-own-", "の商品を管理する利用者を識別する"),
        ("Identities-use-", "の商品を利用するメンバーを識別する"),
    ):
        if name.startswith(prefix):
            return f"プロジェクト「{name.removeprefix(prefix)}」{action}。"
    if name.startswith("Bindings-SampleGateway-"):
        if kind == "AWS::ApiGatewayV2::Route":
            return "IAM認証を通ったHTTPリクエストを対象環境のサンプルAPIへ転送する。"
        if kind == "AWS::ApiGatewayV2::Integration":
            return "サンプル提供元のGatewayと対象環境のLambdaの間で要求と応答を受け渡す。"
        if kind == "AWS::Lambda::Permission":
            return "サンプル提供元のこのルートから対象環境のLambda公開版の呼び出しを許可する。"
    if name.startswith("Gateway-"):
        if kind == "AWS::ApiGatewayV2::Route":
            if "--invoke--" in name:
                return "商品APIの呼び出しを利用権の検査を経てバックエンドに渡す。"
            return "ポータル画面からのAPI操作をバックエンドに渡す。"
        if kind == "AWS::ApiGatewayV2::Integration":
            return "HTTPリクエストと応答をAPI GatewayとFastAPIの間で受け渡す。"
        if kind == "AWS::Lambda::Permission":
            if "ProjectAccess" in name:
                return "API Gatewayが商品APIの認可関数を呼び出せるようにする。"
            return "このHTTPルートからバックエンド関数の呼び出しを許可する。"
    subject = name.removesuffix("Role").removesuffix("Logs")
    if subject in PURPOSES and kind in SUPPORT:
        return PURPOSES[subject] + SUPPORT[kind] + "。"
    parent = name
    while parent:
        parent = parent.rpartition("-")[0]
        subject = parent.removesuffix("Role").removesuffix("Logs")
        if kind in SUPPORT and (purpose := PURPOSES.get(parent) or PURPOSES.get(subject)):
            return purpose + SUPPORT[kind] + "。"
    raise ValueError(f"{name} ({kind}): リソースの用途が未定義です")
