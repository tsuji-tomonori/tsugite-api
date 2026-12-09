"""運用ログの出力項目、和名、値域を定義し、JSONへの変換時に検証する。"""

import json
from collections.abc import Mapping
from functools import cache
from types import UnionType
from typing import Annotated, Literal, TypedDict, Union, get_args, get_origin, get_type_hints

Level = Literal["INFO", "WARN", "ERROR", "CRITICAL"]
Source = Literal["api", "authorizer", "browser", "dependency", "migration", "model", "sample", "worker"]
Event = Literal[
    "chat.agent",
    "chat.job_skipped",
    "chat.model_unavailable",
    "chat.worker_error",
    "dependency.log",
    "http.access",
    "invoke.authorization",
    "model.complete",
    "model.failure",
    "schema.migration",
    "schema.migration_failed",
    "ui.error",
]
Screen = Literal[
    "alerts",
    "api",
    "apply",
    "attributes",
    "audit",
    "catalog",
    "catalog-interest",
    "console",
    "dashboard",
    "departments",
    "edit",
    "guide",
    "home",
    "inbox",
    "inquiries",
    "inventory",
    "keys",
    "login",
    "logs",
    "member-profile",
    "members",
    "metadata",
    "metrics",
    "mine",
    "notifications",
    "profile",
    "projects",
    "register",
    "workspace",
]


class LogRecord(TypedDict):
    """すべての出力元に共通する項目。"""

    at: Annotated[str, "発生日時", "イベントが発生したUTC日時をISO 8601形式で記録する。"]
    level: Annotated[
        Level,
        "重要度",
        "正常処理、利用者起因の問題、処理失敗、運用者による復旧が必要な障害の順で分類する。",
    ]
    event: Annotated[Event, "事象名", "何が起きたかを、処理の種類を表す固定の識別名で記録する。"]
    source: Annotated[Source, "発生元", "イベントを記録したアプリケーションの構成要素。"]
    reason: Annotated[
        str | None,
        "原因",
        "HTTPエラーは http_ とステータスの組み合わせ。個別の判定理由や例外のクラス名があれば優先する。",
    ]
    request_id: Annotated[
        str | None, "要求ID", "応答ヘッダーまたは呼び出し元と照合するリクエスト識別子。"
    ]
    method: Annotated[str | None, "HTTPメソッド", "呼び出しで受け取ったHTTPメソッド。"]
    route: Annotated[str | None, "経路", "個別の値を除いたリクエストのパステンプレート。"]
    operation: Annotated[str | None, "操作", "実行した画面操作、API操作、モデルの役割、または移行操作。"]
    screen: Annotated[Screen | None, "画面ID", "呼び出し元として識別できた画面。未登録の画面はnull。"]
    status: Annotated[int | None, "HTTPステータス", "呼び出しに対して実際に返した応答コード。"]
    actor_id: Annotated[str | None, "操作者ID", "操作を行った利用者またはシステムの識別子。"]
    target_subject_id: Annotated[str | None, "対象利用者ID", "操作の対象となった利用者の識別子。"]
    asset_id: Annotated[str | None, "商品ID", "対象のAPIカタログ商品の識別子。"]
    operator_action: Annotated[
        str | None, "復旧手順", "運用者が確認すべき対象、修正方法と復旧の確認方法。"
    ]


class ServerContext(LogRecord):
    """サーバー上で毎回付加する実行情報。"""

    timestamp: Annotated[str, "記録日時", "CloudWatchで照合するUTC日時。発生日時と同じ値。"]
    trace_id: Annotated[str, "追跡ID", "セッションや要求を複数の関数にまたがって追跡する識別子。"]
    user_id: Annotated[str | None, "利用者ID", "検証済みの実行コンテキストまたは操作者から得た識別子。"]


class ServerLogRecord(ServerContext, total=False):
    """処理の種類に応じてサーバーが追加する項目。"""

    lambda_name: Annotated[str | None, "関数名", "実行中のLambda関数の名前。"]
    lambda_version: Annotated[str | None, "関数の版", "実行中のLambda関数のバージョン。"]
    lambda_alias: Annotated[
        str | None, "関数の別名", "呼び出し先のエイリアス。バージョン指定や未指定ではnull。"
    ]
    lambda_request_id: Annotated[str, "関数実行ID", "Lambdaの呼び出しごとの識別子。"]
    resource: Annotated[
        str | None, "処理対象", "エンドポイント、モデルの役割、または依存ライブラリのロガー名。"
    ]
    model_duration_ms: Annotated[
        float, "推論処理時間", "モデルのハンドラーが応答または例外を返すまでのミリ秒。"
    ]
    model_compute_gb_seconds: Annotated[
        float, "推論使用量", "実測秒数にLambda割当メモリのGiBを掛けた計算使用量。"
    ]
    prompt_id: Annotated[str, "プロンプト版", "役割とシステム指示のハッシュで識別する版。"]
    model_id: Annotated[str | None, "モデルID", "推論に使用したモデルの識別子。"]
    path_params: Annotated[
        dict[str, str | None],
        "パス引数",
        "呼び出し元パスの宣言済み引数と記録用の値。機微な値はマスクする。",
    ]
    query_params: Annotated[
        dict[str, str | None],
        "クエリ引数",
        "呼び出し元クエリの宣言済み引数と記録用の値。機微な値はマスクする。",
    ]
    upstream_path_params: Annotated[
        dict[str, str | None],
        "転送先パス引数",
        "転送先パスの宣言済み引数と記録用の値。機微な値はマスクする。",
    ]
    upstream_query_params: Annotated[
        dict[str, str | None],
        "転送先クエリ引数",
        "転送先クエリの宣言済み引数と記録用の値。機微な値はマスクする。",
    ]
    errorType: Annotated[str, "例外の種類", "捕捉した例外のクラス名。"]
    upstream_http: Annotated[
        dict[str, str],
        "接続先HTTP応答",
        "失敗した接続のメソッド・URL・ステータスと転送先。任意のパスや認証情報は伏せる。",
    ]
    stackTrace: Annotated[list[str], "例外発生箇所", "フレームごとのファイル名、行番号、関数名。"]
    message: Annotated[str, "障害応答本文", "サンプル商品APIが障害時に返したエラー応答。"]


@cache
def field_definitions(contract):
    return {
        name: get_args(annotation)
        for name, annotation in get_type_hints(contract, include_extras=True).items()
    }


def matches(value, kind):
    origin = get_origin(kind)
    args = get_args(kind)
    if origin is Literal:
        return value in args
    if origin in (Union, UnionType):
        return any(matches(value, option) for option in args)
    if origin is dict:
        return isinstance(value, dict) and all(
            matches(k, args[0]) and matches(v, args[1]) for k, v in value.items()
        )
    if origin is list:
        return isinstance(value, list) and all(matches(item, args[0]) for item in value)
    return type(value) is kind


def encode(record: Mapping[str, object], contract: type[LogRecord]) -> str:
    fields = field_definitions(contract)
    if missing := contract.__required_keys__ - record.keys():
        raise ValueError(f"ログの必須項目がありません: {sorted(missing)}")
    for name, value in record.items():
        if name not in fields or not matches(value, fields[name][0]):
            raise ValueError(f"ログの項目または値が不正です: {name}")
    return json.dumps(dict(record), ensure_ascii=False)
