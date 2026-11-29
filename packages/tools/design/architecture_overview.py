"""合成したAWSリソースと参照関係から、日本語のアーキテクチャ全体図を描く。"""

import re
from collections import Counter
from html import escape

BLUE = "#91beff"
MINT = "#77dfc3"
GOLD = "#ffbd83"
VIOLET = "#c3afff"
INK = "#e9f1f8"
MUTED = "#afbdcc"


def label(x, y, value, size=18, color=INK, weight=400):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}">{escape(str(value))}</text>'
    )


def card(x, y, width, color, service, title, detail):
    return "".join(
        [
            f'<rect x="{x}" y="{y}" width="{width}" height="98" rx="8" '
            f'fill="#16222e" stroke="{color}" stroke-width="1.5"/>',
            label(x + 16, y + 24, service, 15, color, 600),
            label(x + 16, y + 55, title, 23, INK, 700),
            label(x + 16, y + 81, detail, 16, MUTED),
        ]
    )


def arrow(path):
    return f'<path d="{path}" fill="none" stroke="#a1b7cb" stroke-width="2" marker-end="url(#tip)"/>'


def render(resources, settings):
    """設定値は図に必要な項目だけを選び、接続先アドレスや秘密値は掲載しない。"""
    props = {
        key: dict(settings("", resource.get("Properties", {}))) for key, resource in resources.items()
    }

    def find(kind, component="", **properties):
        return next(
            (
                key
                for key, resource in resources.items()
                if resource["Type"] == "AWS::" + kind
                and (not component or resource["Metadata"]["Tsugite"]["Component"] == component)
                and all(props[key].get(field) == value for field, value in properties.items())
            ),
            "",
        )

    def refs(key, field):
        value = props.get(key, {}).get(field, "")
        result = re.findall(r"\$\{(?:Ref|GetAtt):([^}.]+)", value)
        return [
            next(iter(refs(ref, "FunctionName")), ref)
            if resources.get(ref, {}).get("Type") == "AWS::Lambda::Alias"
            else ref
            for ref in result
        ]

    def related(key, field, target):
        return target in refs(key, field)

    def env(key, variable):
        return next(iter(refs(key, "Environment.Variables." + variable)), "")

    edge = find("CloudFront::Distribution")
    web = find("S3::Bucket", "Portal")
    pool = find("Cognito::UserPool")
    gate = find("ApiGatewayV2::Api", "Gateway")
    api = find("Lambda::Function", Handler="app.main.handler")
    access = find("Lambda::Function", Handler="api_auth.authorizer.handler")
    integration = find("ApiGatewayV2::Integration", "Gateway")
    authorizer = find("ApiGatewayV2::Authorizer", "Gateway")
    stage = find("ApiGatewayV2::Stage", "Gateway")
    logs = find("Logs::LogGroup", "Gateway")
    database = env(api, "DSQL_HOST")
    specs = env(api, "SPEC_BUCKET")
    worker = env(api, "CHAT_WORKER")
    jobs = env(worker, "CHAT_TABLE")
    parameter = find("SSM::Parameter", "Bindings")
    config = props.get(parameter, {})
    kinds = Counter(
        v for k, v in config.items() if k.startswith("Value.targets.") and k.endswith(".kind")
    )
    routes = [key for key in resources if related(key, "ApiId", gate) and "RouteKey" in props[key]]
    guarded = [
        props[key]["RouteKey"].split(" ", 1)[-1]
        for key in routes
        if related(key, "AuthorizerId", authorizer)
    ]
    origins = {
        value: refs(edge, field.removesuffix(".Id") + ".DomainName")
        for field, value in props.get(edge, {}).items()
        if field.startswith("DistributionConfig.Origins[") and field.endswith(".Id")
    }
    cf = props.get(edge, {})
    patterns = [
        value
        for field, value in cf.items()
        if field.endswith(".PathPattern")
        and gate in origins.get(cf.get(field.removesuffix(".PathPattern") + ".TargetOriginId"), [])
    ]
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="1200" viewBox="0 0 1120 1200" '
        'role="img" aria-labelledby="title desc" xml:lang="ja">',
        '<title id="title">継手API｜アーキテクチャ全体図</title>',
        '<desc id="desc">画面配信とAPI受付から、データ保存、商品APIの実行、チャットのモデル呼び出しまでの主要経路。</desc>',
        '<defs><marker id="tip" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" '
        'orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="#a1b7cb"/></marker></defs>',
        '<rect width="1120" height="1200" fill="#101820"/>',
        '<g font-family="Noto Sans CJK JP, Hiragino Sans, Yu Gothic, sans-serif">',
        '<path d="M40 37 H77" stroke="#77dfc3" stroke-width="4"/>',
        label(90, 43, "継手API   /   システム設計", 17, MINT, 600),
        label(40, 110, "アーキテクチャ全体図", 48, INK, 700),
        label(42, 151, "ポータルから商品APIとチャットを利用するまで", 22, MUTED),
        '<path d="M40 176 H1080 M40 1128 H1080" stroke="#3c4c5d"/>',
        card(400, 205, 320, BLUE, "利用者", "ブラウザー", "ポータルの操作・商品APIの利用"),
    ]

    for x, y, color, name in [
        (802, 221, BLUE, "入口・配信"),
        (950, 221, VIOLET, "認証・記録"),
        (802, 259, GOLD, "処理・実行"),
        (950, 259, MINT, "データ・設定"),
    ]:
        svg.append(f'<rect x="{x}" y="{y}" width="10" height="10" fill="{color}"/>')
        svg.append(label(x + 18, y + 12, name, 16, MUTED))

    def node(key, x, y, width, color, service, title, detail):
        if key in resources:
            svg.append(card(x, y, width, color, service, title, detail))

    def link(enabled, path):
        if enabled:
            svg.append(arrow(path))

    mfa = {"ON": "多要素認証が必須", "OPTIONAL": "多要素認証を選択可能"}
    node(
        pool,
        40,
        205,
        282,
        VIOLET,
        "Amazon Cognito",
        "ログイン",
        mfa.get(props.get(pool, {}).get("MfaConfiguration", ""), "利用者を認証"),
    )
    link(pool, "M400 254 H324")
    node(edge, 400, 347, 320, BLUE, "Amazon CloudFront", "ポータルの入口", "リクエストのパスで振り分け")
    link(edge, "M560 303 V345")
    node(web, 798, 347, 282, BLUE, "Amazon S3", "画面の配信元", "HTML・スタイル・アプリ一式")
    link(
        web in origins.get(cf.get("DistributionConfig.DefaultCacheBehavior.TargetOriginId"), []),
        "M720 396 H796",
    )
    node(gate, 400, 489, 320, BLUE, "Amazon API Gateway", "HTTP API", "ポータル操作・商品API呼び出し")
    link(patterns, "M560 445 V487")
    if patterns:
        svg.append(label(580, 476, " /" + patterns[0].lstrip("/"), 16, BLUE))
    node(access, 798, 489, 282, VIOLET, "AWS Lambda", "呼び出し認可", "対象経路  " + "、".join(guarded))
    link(guarded and related(authorizer, "AuthorizerUri", access), "M720 538 H796")
    retention = props.get(logs, {}).get("RetentionInDays")
    node(
        logs,
        40,
        489,
        282,
        VIOLET,
        "Amazon CloudWatch Logs",
        "アクセスログ",
        f"HTTP APIの記録を{retention}日保存" if retention else "HTTP APIの記録",
    )
    link(related(stage, "AccessLogSettings.DestinationArn", logs), "M400 538 H324")
    node(
        api,
        400,
        631,
        320,
        GOLD,
        "AWS Lambda  /  FastAPI",
        "バックエンド",
        "カタログ・公開・利用申請・承認",
    )
    link(
        any(related(key, "Target", integration) for key in routes)
        and related(integration, "IntegrationUri", api),
        "M560 587 V629",
    )
    node(
        database, 40, 631, 282, MINT, "Amazon Aurora DSQL", "業務データ", "商品・組織・利用権・監査記録"
    )
    link(database, "M400 680 H324")
    node(specs, 798, 631, 282, MINT, "Amazon S3", "API仕様の保管", "公開したOpenAPI定義の履歴")
    link(specs, "M720 680 H796")
    bound = parameter and config.get("Name") == props.get(api, {}).get(
        "Environment.Variables.HUB_SETTINGS_PARAMETER"
    )
    node(
        parameter, 40, 804, 282, MINT, "AWS Systems Manager", "接続設定", "Parameter Storeで接続先を特定"
    )
    link(bound, "M450 729 V750 H181 V802")
    if bound and kinds:
        svg.append(
            card(
                40,
                989,
                282,
                GOLD,
                "CDKの接続先設定",
                "提供元の商品API",
                " ／ ".join(
                    f"{'Lambda' if k == 'lambda' else k.upper()} {v}件" for k, v in sorted(kinds.items())
                ),
            )
        )
        svg.append(arrow("M495 729 V770 H352 V1038 H324"))
    node(
        worker,
        400,
        804,
        320,
        GOLD,
        "AWS Lambda  /  エージェント",
        "チャットワーカー",
        "業務データの検索・モデルの呼び出し",
    )
    link(worker, "M590 729 V802")
    if worker:
        svg.append(label(597, 758, "非同期実行", 16, GOLD))
    node(jobs, 798, 804, 282, MINT, "Amazon DynamoDB", "チャットジョブ", "進捗と回答を一時保存")
    link(jobs, "M720 853 H796")
    link(jobs and env(api, "CHAT_TABLE") == jobs, "M690 729 V776 H939 V802")
    models = [
        ("CHAT_DECISION", "判定モデル", "検索用のベクトル化"),
        ("CHAT_TOOL", "ツール選択", "検索対象の選択"),
        ("CHAT_GENERATE", "回答生成", "根拠を使った回答"),
    ]
    for i, (variable, title, detail) in enumerate(models):
        model = env(worker, variable)
        x = 398 + 233 * i
        node(model, x, 989, 216, GOLD, "AWS Lambda", title, detail)
        link(model, f"M560 902 V947 H{x + 108} V987")
    svg += [
        label(40, 1172, "AWS CDK  /  CloudFormation", 17, MUTED),
        label(605, 1172, "矢印は要求・参照・書き込みの向きを示します", 18, MUTED),
        "</g></svg>",
    ]
    return "\n".join(svg) + "\n"
