"""配布単位間のPython依存を構文木から検査する。"""

import ast
from importlib.util import resolve_name

from .project import ROOT

# モデルはエージェントと別のLambdaとして配布するため、長い接頭辞から判定する。
MODULES = {
    "tsugite_logging": "共通ログ",
    "model": "モデル",
    "agent": "エージェント",
    "api_auth": "API呼び出し認証",
    "app": "バックエンド",
    "tsugite_db": "データベース",
    "web_app": "フロント",
    "src": "インフラ",
    "sample_api": "サンプルAPI",
    "tools": "開発ツール",
    "tests": "テスト",
}
PACKAGE_MODULES = {
    "logging": "tsugite_logging",
    "agent": "agent",
    "model": "model",
    "api-auth": "api_auth",
    "backend": "app",
    "database": "tsugite_db",
    "frontend": "web_app",
    "infra": "src",
    "tools": "tools",
    "sample_api": "sample_api",
}
# Lambda ZIP の直下に配置するモジュールの import 名を実ファイルから取得する。
FLAT_MODULES = {
    path.stem: f"{package}.{path.stem}"
    for package in ("agent", "model")
    for path in (ROOT / "packages" / package / "src").glob("*.py")
}
# SDKの境界も検査し、画面でのDB接続や実行用コードへのCDKの混入を検出する。
LIBRARIES = {
    "sqlalchemy": "データベース",
    "alembic": "データベース",
    "fastapi": "HTTPフレームワーク",
    "aws_cdk": "インフラ",
    "constructs": "インフラ",
    "js": "フロント",
    "pyodide": "フロント",
    "puepy": "フロント",
    "onnxruntime": "モデル",
    "tokenizers": "モデル",
}
ALLOWED = {
    "共通ログ": set(),
    "API呼び出し認証": {"共通ログ", "バックエンド", "データベース", "HTTPフレームワーク"},
    "バックエンド": {"共通ログ", "データベース", "エージェント", "HTTPフレームワーク"},
    "サンプルAPI": {"共通ログ", "HTTPフレームワーク"},
    "データベース": set(),
    "フロント": {"共通ログ"},
    "インフラ": set(),
    "モデル": {"共通ログ"},
    "エージェント": set(),
    "開発ツール": {
        "共通ログ",
        "サンプルAPI",
        "HTTPフレームワーク",
        "バックエンド",
        "データベース",
        "フロント",
        "インフラ",
        "エージェント",
        "モデル",
    },
}


def canonical(module):
    parts = module.split(".")
    if len(parts) >= 2 and parts[0] == "packages" and parts[1] in PACKAGE_MODULES:
        prefix = PACKAGE_MODULES[parts[1]]
        tail = parts[2:]
        if tail[:1] == ["tests"]:
            return ".".join(tail)
        if parts[1] in {"agent", "model"} and tail[:1] == ["src"]:
            return ".".join((prefix, *tail[1:]))
        if prefix == "src" and tail[:1] == ["src"]:
            return ".".join(tail)
        if tail[:2] == ["src", prefix]:
            tail = tail[2:]
        return ".".join((prefix, *tail))
    if parts[0] in FLAT_MODULES:
        return ".".join((FLAT_MODULES[parts[0]], *parts[1:]))
    return module


def layer(module):
    for prefix, owner in MODULES.items():
        if module == prefix or module.startswith(prefix + "."):
            return owner
    return LIBRARIES.get(module.partition(".")[0])


def dependencies(tree, package):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, canonical(alias.name)
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            for alias in node.names:
                yield node.lineno, canonical(f"{base}.{alias.name}")


def source_module(path):
    parts = path.with_suffix("").parts
    if parts[0] == "packages":
        if len(parts) < 3 or parts[1] not in PACKAGE_MODULES:
            raise ValueError(f"{path}: 新しいパッケージの依存規則を定義してください")
        if parts[2] == "src":
            return canonical(".".join(parts))
        # CDKの起動スクリプトやAlembicの移行も所属パッケージの規則で検査する。
        return ".".join((PACKAGE_MODULES[parts[1]], *parts[2:]))
    return ".".join(parts)


def forbidden_adapter(module, imported):
    def uses(*prefixes):
        return any(imported == prefix or imported.startswith(prefix + ".") for prefix in prefixes)

    aws = uses("boto3", "botocore")
    network = uses("urllib.request", "http.client", "socket", "requests", "httpx", "aiohttp")
    persistence = uses("sqlalchemy", "tsugite_db", "sqlite3", "psycopg")
    if module.startswith("agent."):
        return aws or network or persistence
    if module.startswith("model."):
        return persistence or (aws and module != "model.model_runtime")
    if module.startswith("web_app."):
        return (
            aws
            or network
            or persistence
            or (
                uses("pyodide.http", "js.fetch", "js.XMLHttpRequest")
                and not module.startswith("web_app.apis.")
            )
        )
    return module.startswith(("app.schemas.", "app.outputs.")) and (
        aws or network or persistence or uses("app.apis", "app.integrations")
    )


def dependency_violations(path, source):
    module = source_module(path)
    owner = layer(module)
    if owner not in ALLOWED:
        raise ValueError(f"{path}: 実装の所属層を特定できません")
    errors = []
    for line, imported in dependencies(ast.parse(source, filename=str(path)), module.rpartition(".")[0]):
        target = layer(imported)
        if forbidden_adapter(module, imported):
            adapter = target or (
                "AWS SDK" if imported.partition(".")[0] in {"boto3", "botocore"} else "外部入出力"
            )
            errors.append(f"{path}:{line}: {owner}から{adapter}への依存 {imported} はこの層の責務外です")
            continue
        if target is None or target == owner or target in ALLOWED[owner]:
            continue
        if module == "app.integrations.upstream" and imported in {
            "sample_api.main.app",
            "sample_api.main.PRODUCTS",
        }:
            continue  # ローカルでのみ同じFastAPIアプリを呼ぶ。
        # チャット検索だけがブラウザーに依存しないガイド本文と検索関数を共有する。
        if module == "app.core.chat_search" and imported.split(".")[:3] in (
            ["web_app", "content", "guide_content"],
            ["web_app", "content", "guide_search"],
        ):
            continue
        errors.append(f"{path}:{line}: {owner}から{target}への依存 {imported}")
    return errors
