"""配布コードの構造・データアクセス・障害処理に関する開発要件を確認する。"""

import ast
import os
import re
import subprocess
import tokenize
from graphlib import CycleError, TopologicalSorter

import pytest

from .dependencies import dependencies, source_module
from .project import ROOT, project_files
from .rule_sources import API, calls, keyword, modules, require_clean, routed_functions


def test_route_policy_declarations():
    """ポータルのルートが業務状態を直接書き換えず、状態遷移をドメイン層に委譲する。"""
    bad = []
    for path, tree in modules(API).items():
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.ctx, ast.Store)
                and node.attr in {"state", "status"}
            ):
                bad.append((path, node.lineno))
            if isinstance(node, ast.Match) and any(
                label in ast.unparse(node.subject).split(".") for label in ("status", "state")
            ):
                bad.append((path, node.lineno))
    require_clean(bad, "状態別の業務分岐をcoreの判定関数へ移してください")


def test_private_imports():
    """配布コードから他のモジュールの非公開名を直接インポートしない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in ast.walk(t)
            if isinstance(n, (ast.ImportFrom, ast.Import))
            and any(
                part.startswith("_") and not part.startswith("__")
                for a in n.names
                for part in ((getattr(n, "module", "") or "") + "." + a.name).split(".")
            )
        ),
        "非公開名は定義元の公開インターフェースを介して利用してください",
    )


def test_domain_import_graph():
    """画面とポータルAPIの機能間依存を検査し、循環があれば経路を報告する。"""
    for prefix, root in (("web_app.pages.", "packages/frontend/src/web_app/pages"), ("app.apis.", API)):
        graph = {}
        for path, tree in modules(root).items():
            module = source_module(path)
            feature = module.removeprefix(prefix).split(".")[0]
            for _, name in dependencies(tree, module.rpartition(".")[0]):
                if prefix == "web_app.pages." and name.startswith("pages."):
                    name = "web_app." + name
                if name.startswith(prefix):
                    target = name.removeprefix(prefix).split(".")[0]
                    if target != feature and feature != "__init__":
                        graph.setdefault(feature, set()).add(target)
        try:
            order = tuple(
                TopologicalSorter({f: sorted(targets) for f, targets in graph.items()}).static_order()
            )
        except CycleError as error:
            # TopologicalSorter は逆向きの前提関係を返すので、インポート方向に戻す。
            cycle = error.args[1][-1:0:-1]
            start = cycle.index(min(cycle))
            trace = " -> ".join(cycle[start:] + cycle[: start + 1])
            raise AssertionError(f"{prefix} の機能間に循環参照があります: {trace}") from None
        positions = {feature: index for index, feature in enumerate(order)}
        assert set(positions) == set(graph).union(*graph.values())
        assert all(
            positions[dependency] < positions[feature]
            for feature, targets in graph.items()
            for dependency in targets
        ), f"{prefix} の依存先は参照する機能より先に並べてください"


def test_routes_use_sdk_factory():
    """ポータルのルートからAWS SDKクライアントを直接生成せず、共通設定を使う。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules(API).items()
            for name, n in calls(t)
            if name in {"boto3.client", "boto3.resource", "boto3.Session"}
        ),
        "クライアント生成を共通の接続関数に移してください",
    )


def test_runtime_file_size():
    """配布モジュールのコードを850行以内に収める。"""
    require_clean(
        (
            (path, 1)
            for path, tree in modules().items()
            if max((getattr(node, "end_lineno", 0) or 0 for node in ast.walk(tree)), default=0) > 850
        ),
        "850行を超えるファイルを責務で分けてください",
    )


def test_runtime_complexity():
    """配布関数の分岐数を65以下に収める。"""
    bad = []
    for p, t in modules().items():
        for f in ast.walk(t):
            if (
                isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))
                and sum(
                    isinstance(
                        n,
                        (
                            ast.If,
                            ast.IfExp,
                            ast.For,
                            ast.While,
                            ast.ExceptHandler,
                            ast.comprehension,
                            ast.match_case,
                        ),
                    )
                    for n in ast.walk(f)
                )
                > 65
            ):
                bad.append((p, f.lineno))
    require_clean(bad, "分岐65個を超える関数を責務で分けてください")


def test_workflow_version(record_property):
    """CDKで永続ステートマシンを追加する場合、物理名にバージョンを指定する。"""
    machines = [
        (path, call)
        for path, tree in modules("packages/infra/src").items()
        for name, call in calls(tree)
        if name.rsplit(".", 1)[-1] in {"StateMachine", "CfnStateMachine"}
    ]
    record_property("対象件数", len(machines))
    require_clean(
        (
            (path, call.lineno)
            for path, call in machines
            if not re.search(
                r"[-_]v[1-9][0-9]*$", str(getattr(keyword(call, "state_machine_name"), "value", ""))
            )
        ),
        "ステートマシンの物理名に -v1 のような版を付けてください",
    )


def test_loop_queries():
    """一覧取得の反復中にSQLを発行せず、行ごとの検索を一括取得にまとめる。"""
    bad = []
    for p, t in modules(API).items():
        for n in ast.walk(t):
            if isinstance(
                n, (ast.For, ast.AsyncFor, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
            ):
                body = (
                    n.body
                    if isinstance(n, (ast.For, ast.AsyncFor))
                    else [n.elt]
                    if hasattr(n, "elt")
                    else [n.key, n.value]
                )
                for stmt in body:
                    for name, c in calls(stmt):
                        if name in {"db.execute", "db.scalar", "db.scalars", "db.get", "db.query"}:
                            bad.append((p, c.lineno))
    require_clean(bad, "ループの外で必要な行を取得してください")


def test_sql_projection():
    """本番に配布するSQLのSELECT句で全列をワイルドカード指定しない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in ast.walk(t)
            if isinstance(n, ast.Constant)
            and isinstance(n.value, str)
            and re.search(r"\bselect\s+(?:distinct\s+)?(?:\w+\.)?\*", n.value, re.I)
        ),
        "必要な列名をSELECT句に明記してください",
    )


def test_transport_timeout():
    """Pythonの外部HTTPクライアント生成と単発リクエストに明示的なタイムアウトを指定する。"""
    bad = []
    for p, t in modules().items():
        for name, c in calls(t):
            if name in {"urllib.request.urlopen", "httpx.Client", "httpx.AsyncClient"} or (
                name.startswith(("httpx.", "requests."))
                and name.split(".")[-1] in {"get", "post", "request", "put", "delete", "patch", "head"}
            ):
                limit = keyword(c, "timeout")
                if limit is None or isinstance(limit, ast.Constant) and limit.value is None:
                    bad.append((p, c.lineno))
    require_clean(bad, "HTTPクライアントに有限のtimeoutを指定してください")


def test_handler_file_io():
    """HTTPハンドラー内で同期的なファイル読み書きを行わない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules(API).items()
            for f in routed_functions(t)
            for name, n in calls(f)
            if name in {"open", "io.open"}
            or name.endswith((".read_bytes", ".write_bytes", ".read_text", ".write_text"))
        ),
        "同期ファイル操作をハンドラーの外に移してください",
    )


def test_route_environment():
    """HTTPルートの設定取得は設定モジュールを経由する。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules(API).items()
            for n in ast.walk(t)
            if (isinstance(n, ast.Attribute) and ast.unparse(n) in {"os.environ", "os.getenv"})
            or (
                isinstance(n, ast.ImportFrom)
                and n.module == "os"
                and any(a.name in {"environ", "getenv"} for a in n.names)
            )
        ),
        "環境変数の意味に応じた設定関数をcore.configに置いてください",
    )


def test_empty_exception_handlers():
    """配布するPythonコードに空の例外処理を残さない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in ast.walk(t)
            if isinstance(n, ast.ExceptHandler)
            and all(
                isinstance(s, ast.Pass) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)
                for s in n.body
            )
        ),
        "失敗時の戻り値、記録または再送出を明示してください",
    )


def test_broad_error_fallback():
    """原因を記録せず広い例外を空の戻り値に変換しない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in ast.walk(t)
            if isinstance(n, ast.ExceptHandler)
            and (n.type is None or ast.unparse(n.type) in {"Exception", "BaseException"})
            and len(n.body) == 1
            and isinstance(n.body[0], ast.Return)
            and (n.body[0].value is None or ast.unparse(n.body[0].value) in {"None", "{}", "[]"})
        ),
        "原因を記録するか、回復できる特定の例外を扱ってください",
    )


def test_payment_idempotency(record_property):
    """決済SDKで支払いを作成する場合は同じ操作の再送に使う冪等キーを渡す。"""
    payments = [
        (path, call)
        for path, tree in modules().items()
        for name, call in calls(tree)
        if name.lower().endswith((".paymentintent.create", ".payment_intents.create", ".charge.create"))
    ]
    record_property("対象件数", len(payments))
    require_clean(
        (
            (path, call.lineno)
            for path, call in payments
            if not any(
                k.arg == "idempotency_key"
                or k.arg in {"options", "request_options"}
                and isinstance(k.value, ast.Dict)
                and any(getattr(v, "value", None) == "idempotency_key" for v in k.value.keys)
                for k in call.keywords
            )
        ),
        "決済作成呼び出しにidempotency_keyを渡してください",
    )


@pytest.mark.parametrize(
    ("case", "module_name", "service"),
    (
        pytest.param(
            "provider-lambda",
            "upstream",
            "lambda",
            id="provider-lambda",
            marks=pytest.mark.case_detail("提供元Lambdaに渡す設定に総試行回数が明示されている。"),
        ),
        pytest.param(
            "provider-secret",
            "upstream",
            "secretsmanager",
            id="provider-secret",
            marks=pytest.mark.case_detail("提供元接続の資格情報を取得するSDKにも同じ設定を渡す。"),
        ),
        pytest.param(
            "chat-lambda",
            "chat_jobs",
            "lambda",
            id="chat-lambda",
            marks=pytest.mark.case_detail("チャットがワーカーとモデルを呼ぶSDKに総試行回数を指定する。"),
        ),
    ),
)
def test_external_retry_policy(monkeypatch, record_property, case, module_name, service):
    """提供元APIとモデルワーカー用LambdaのAWS接続には明示的な再試行回数を設定する。"""
    from types import SimpleNamespace
    from unittest.mock import Mock

    from app.core import chat_jobs
    from app.integrations import upstream

    module = upstream if module_name == "upstream" else chat_jobs
    path = "packages/backend/src/app/" + (
        "integrations/upstream.py" if module is upstream else "core/chat_jobs.py"
    )
    clients = [c for t in modules(path).values() for name, c in calls(t) if name == "boto3.client"]
    assert clients, f"[sdk-retry-{case}-declaration] {path}"
    limits = set()
    for c in clients:
        config = keyword(c, "config")
        assert isinstance(config, ast.Call), f"[sdk-retry-{case}-declaration] {path}"
        retry = keyword(config, "retries")
        assert isinstance(retry, ast.Dict), f"[sdk-retry-{case}-declaration] {path}"
        limit = ast.literal_eval(retry).get("total_max_attempts")
        assert type(limit) is int and limit >= 1, f"[sdk-retry-{case}-attempts] {limit=!r}"
        limits.add(limit)

    factory = module.aws if module is upstream else module.lambda_client
    sdk = Mock()
    monkeypatch.setattr(module, "boto3", SimpleNamespace(client=sdk))
    factory.cache_clear()
    try:
        client = factory(service) if module is upstream else factory()
    finally:
        factory.cache_clear()
    assert sdk.call_count == 1 and client is sdk.return_value, (
        f"[sdk-retry-{case}-factory] SDKへの生成要求が一意でない"
    )
    actual = sdk.call_args
    assert actual.args == (service,), f"[sdk-retry-{case}-service] {actual.args=!r}"
    configured = actual.kwargs.get("config")
    retries = getattr(configured, "retries", {}) or {}
    actual_limit = retries.get("total_max_attempts")
    assert type(actual_limit) is int and actual_limit in limits, (
        f"[sdk-retry-{case}-effective] {actual_limit=!r} {limits=!r}"
    )
    record_property("sdk_service", service)
    record_property("total_max_attempts", actual_limit)


def test_no_python_eval():
    """配布コードはPython式や文を文字列から実行しない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for name, n in calls(t)
            if name in {"eval", "exec", "builtins.eval", "builtins.exec"}
        ),
        "文字列の動的実行を削除してください",
    )


def _lint_reason_text(value: str) -> bool:
    value = value.lstrip().removeprefix("#").lstrip()
    value = re.sub(r"^(?:理由|reason\b)\s*[:：]?\s*", "", value, flags=re.IGNORECASE)
    return not re.match(
        r"^(?:noqa\b|(?:fmt|ruff|flake8|isort|pylint|mypy|type)\s*:)", value, flags=re.IGNORECASE
    ) and any(char.isalpha() for char in value)


def test_lint_suppression_reason():
    """個別のlint抑止には対象コードと説明文を記載する。"""
    bad = []
    for p in project_files(ROOT / "packages", ".py"):
        with p.open("rb") as stream:
            for token in tokenize.tokenize(stream.readline):
                if token.type != tokenize.COMMENT:
                    continue
                marker = re.search(r"#\s*noqa\b", token.string, flags=re.IGNORECASE)
                if marker is None:
                    continue
                tail = token.string[marker.end() :]
                codes = re.match(r":\s*[A-Z]+\d+\b(?:\s*,\s*[A-Z]+\d+\b)*", tail)
                lines = p.read_text(encoding="utf-8").splitlines()
                prior = lines[token.start[0] - 2].lstrip() if token.start[0] > 1 else ""
                if codes is None or not (
                    _lint_reason_text(tail[codes.end() :])
                    or (prior.startswith("#") and _lint_reason_text(prior))
                ):
                    bad.append((p, token.start[0]))
    require_clean(bad, "抑止するルール番号と理由を記載してください")


def _skip_reason_has_issue(name, call):
    reason = keyword(call, "reason")
    if reason is None and call.args and name in {"pytest.skip", "pytest.mark.skip"}:
        reason = call.args[0]
    terms = reason.values if isinstance(reason, ast.JoinedStr) else (reason,)
    return any(
        isinstance(term, ast.Constant) and isinstance(term.value, str) and re.search(r"#\d+", term.value)
        for term in terms
    )


def test_skip_issue():
    """pytestでテストをスキップする場合は理由に追跡Issue番号を記載する。"""
    bad = []
    for base in (ROOT / "packages", ROOT / "tests"):
        for p in project_files(base, ".py"):
            if p.name != "conftest.py" and not p.name.startswith("test_"):
                continue
            for name, n in calls(ast.parse(p.read_bytes())):
                if name in {"pytest.skip", "pytest.mark.skip", "pytest.mark.skipif"} and not (
                    _skip_reason_has_issue(name, n)
                ):
                    bad.append((p, n.lineno))
    require_clean(bad, "skip理由に追跡するIssueの番号を記載してください")


def test_placeholder():
    """配布する具象関数には未実装を示す例外を残さない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in ast.walk(t)
            if isinstance(n, ast.Raise)
            and n.exc
            and ast.unparse(n.exc).split("(")[0] == "NotImplementedError"
        ),
        "未実装の関数を実装するか公開対象から外してください",
    )


def _imports_test_double(node: ast.Import | ast.ImportFrom) -> bool:
    """絶対インポートを完全なモジュール名として照合する。"""
    if isinstance(node, ast.ImportFrom):
        if node.level or node.module is None:
            return False
        names = (node.module, *(f"{node.module}.{alias.name}" for alias in node.names))
    else:
        names = tuple(alias.name for alias in node.names)
    packages = ("unittest.mock", "pytest_mock", "faker")
    return any(
        name == package or name.startswith(package + ".") for name in names for package in packages
    )


def test_test_doubles():
    """本番の配布モジュールからテスト用モックライブラリを参照しない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in ast.walk(t)
            if isinstance(n, (ast.Import, ast.ImportFrom)) and _imports_test_double(n)
        ),
        "テストダブルをtests配下へ移してください",
    )


def test_deprecated_calls():
    """配布コードでは廃止対象の標準ライブラリAPIを使用しない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for name, n in calls(t)
            if name
            in {
                "datetime.datetime.utcnow",
                "datetime.datetime.utcfromtimestamp",
                "asyncio.get_event_loop_policy",
                "logging.warn",
            }
        ),
        "タイムゾーン対応または現行の標準APIに置き換えてください",
    )


def test_secrets_in_runtime():
    """配布対象のソースにGitの秘密検査で禁止した認証情報を含めない。"""
    subprocess.run(
        [
            "git",
            "-c",
            "include.path=" + str(ROOT / ".githooks/secrets.config"),
            "secrets",
            "--scan",
            "--",
            *subprocess.check_output(["git", "ls-files", "-z", "packages/*/src/**"], cwd=ROOT)
            .decode()
            .rstrip("\0")
            .split("\0"),
        ],
        cwd=ROOT,
        env={
            **os.environ,
            "PATH": str(ROOT / "packages/tools/vendor/git-secrets") + ":" + os.environ["PATH"],
        },
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )


def test_strict_boundary_types():
    """厳格型検査対象のDBモデルで明示的なAnyと強制キャストを使用しない。"""
    bad = []
    for p, t in modules("packages/database/src/tsugite_db/models").items():
        for n in ast.walk(t):
            if (
                isinstance(n, ast.ImportFrom)
                and n.module in {"typing", "typing_extensions"}
                and any(a.name in {"Any", "cast"} for a in n.names)
            ):
                bad.append((p, n.lineno))
            if (
                isinstance(n, ast.Attribute)
                and n.attr in {"Any", "cast"}
                and ast.unparse(n.value) in {"typing", "typing_extensions"}
            ):
                bad.append((p, n.lineno))
    require_clean(bad, "永続化する型を具体化してください")


def test_logic_has_package_tests():
    """モデルの配布単位内に、埋め込み・文章生成・取得処理の各モジュールを実行する単体テストを置く。"""
    tests = list(project_files(ROOT / "packages/model/tests", ".py"))
    loaded = set()
    for p in tests:
        if not p.name.startswith("test_"):
            continue
        for name, n in calls(ast.parse(p.read_bytes())):
            if name in {"load_worker", "workers"} and n.args and isinstance(n.args[0], ast.Constant):
                loaded.add(n.args[0].value)
    required = {p.stem for p in modules("packages/model/src") if p.name != "__init__.py"}
    assert required <= loaded, (
        f"packages/model/testsに実行するテストを追加してください: {required - loaded}"
    )


def test_named_python_functions():
    """配布コードの名前付き処理はlambdaの代入を避けて関数宣言で定義する。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules().items()
            for n in t.body
            if isinstance(n, (ast.Assign, ast.AnnAssign)) and isinstance(n.value, ast.Lambda)
        ),
        "名前のある処理はdefで宣言してください",
    )


def test_body_schema():
    """ポータルのJSONリクエストボディに型を明記したOpenAPIスキーマがある。"""
    from app.main import create_app

    found = []
    for path, ops in create_app().openapi()["paths"].items():
        for method, op in ops.items():
            content = op.get("requestBody", {}).get("content", {})
            if "application/json" in content:
                schema = content["application/json"]["schema"]
                assert set(schema) & {"$ref", "type", "anyOf", "oneOf", "allOf"}, (path, method, schema)
                found.append(path)
    assert found


def test_lint():
    """プロジェクトで設定されたリンターが成功する。"""
    subprocess.run(["ruff", "check", "."], cwd=ROOT, check=True)


def test_format():
    """プロジェクトで設定されたフォーマッターの検査が成功する。"""
    subprocess.run(["ruff", "format", "--check", "."], cwd=ROOT, check=True)
