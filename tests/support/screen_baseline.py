"""画面基準の台帳と登録定義を比較する。"""

import ast
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUESTION = "基準測定の問い合わせ"
PRODUCT = "基準測定用の商品"
INQUIRY = "43100000000000000000000000000001"
PHASES = {
    "signin": "継手APIにログイン",
    "new_password": "初回パスワードの変更",
    "setup": "認証アプリの登録",
    "finish_setup": "登録の完了",
    "mfa": "本人確認",
    "forgot": "パスワードの再設定",
    "confirm_reset": "新しいパスワードの設定",
}


@dataclass(frozen=True)
class ScreenCase:
    role: str
    path: str
    heading: str
    body: str = ""


def route_sources(root: Path = ROOT) -> dict[str, str]:
    """登録ソースから検証対象の画面とその定義ファイルを独立に取り出す。"""
    routes = {}
    for file in (root / "packages/frontend/src/web_app/pages").rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "Screen"
            ):
                arg = next((item.value for item in node.keywords if item.arg == "path"), None)
                path = ast.literal_eval(node.args[0] if arg is None else arg)
                assert isinstance(path, str), file.name
                assert path not in routes, "画面のルートが重複しています"
                routes[path] = file.relative_to(root).as_posix()
    return routes


def registered_routes(root: Path = ROOT) -> set[str]:
    """画面回帰の台帳で照合するルートを返す。"""
    return set(route_sources(root))


def require_registry(actual: set[str], expected: set[str]) -> None:
    """登録に対して未検証・廃止の画面を許可しない。"""
    assert actual == expected, (
        f"[ui-baseline-registration] 登録との差分 未試験={sorted(actual - expected)} 廃止={sorted(expected - actual)}"
    )


def registered_login_states() -> set[str]:
    """認証フォームの全画面状態と照合する。"""
    tree = ast.parse(
        (ROOT / "packages/frontend/src/web_app/components/login_views.py").read_text(encoding="utf-8")
    )
    states = [
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "STEPS" for target in node.targets)
    ]
    assert len(states) == 1
    return set(states[0])


def screen_cases(asset: str, product: str, log: str, person: str) -> dict[str, ScreenCase]:
    """画面URLと見出しを固定し、詳細画面には合成の実レコードを渡す。"""
    ordinary = {
        "home": "ホーム",
        "catalog": "APIカタログ",
        "chat": "チャット",
        "guide": "使い方ガイド",
        "console": "APIクライアント",
        "console-history": "実行履歴",
        "dashboard": "利用状況",
        "keys": "APIキー",
        "keys/create": "APIキーを作成",
        "logs": "アクセスログ",
        "mine": "自分の申請",
        "notifications": "通知",
        "inquiries": "問い合わせ",
        "inquiries/create": "新しい問い合わせ",
        "profile": "自分のプロフィール",
    }
    return {
        **{route: ScreenCase("consumer", route, heading) for route, heading in ordinary.items()},
        "api/": ScreenCase("consumer", f"api/{product}", PRODUCT),
        "apply/": ScreenCase("consumer", f"apply/{product}", "利用申請"),
        "guide/": ScreenCase(
            "consumer", "guide/credential", "短期トークン・アプリ・無人ジョブのAPIキーを発行する"
        ),
        "console/": ScreenCase("consumer", f"console/{asset}", "APIクライアント"),
        "logs/": ScreenCase("consumer", f"logs/{log}", "アクセスログ詳細", log),
        "inventory": ScreenCase("provider", "inventory", "提供するAPI", PRODUCT),
        "register": ScreenCase("provider", "register", "APIを登録"),
        "edit/": ScreenCase("provider", f"edit/{product}", "掲載内容を編集"),
        "version-retirement/": ScreenCase(
            "provider", f"version-retirement/{asset}", "旧版の提供終了を予約"
        ),
        "inbox": ScreenCase("provider", "inbox", "届いた申請"),
        "provider-inquiries": ScreenCase(
            "provider", "provider-inquiries?scope=assigned", "提供元への問い合わせ", QUESTION
        ),
        "provider-inquiries/create/": ScreenCase(
            "consumer", f"provider-inquiries/create/{product}", "提供元への問い合わせを作成", PRODUCT
        ),
        "managed-grants": ScreenCase("provider", "managed-grants", "利用権限の管理"),
        "alerts": ScreenCase("leader", "alerts", "アラート"),
        "alerts/create": ScreenCase("leader", "alerts/create", "利用件数のアラートを設定"),
        "audit": ScreenCase("auditor", "audit", "業務操作履歴"),
        "audit-logs": ScreenCase("auditor", "audit-logs", "監査履歴"),
        "audit-logs/": ScreenCase("auditor", f"audit-logs/{log}", "監査履歴詳細", log),
        "attributes/": ScreenCase(
            "admin", "attributes/baseline-kind", "基準属性の値一覧", "合成の属性値"
        ),
        "catalog-interest": ScreenCase("admin", "catalog-interest", "商品利用状況"),
        "departments": ScreenCase("admin", "departments", "部署一覧", "基準測定部"),
        "departments/": ScreenCase(
            "admin", "departments/detail/baseline-dept", "部署の詳細", "基準測定部"
        ),
        "departments/create": ScreenCase("admin", "departments/create", "部署の作成"),
        "departments/edit/": ScreenCase("admin", "departments/edit/baseline-dept", "部署の編集"),
        "departments/member/": ScreenCase("admin", "departments/member/baseline-dept", "部署の所属設定"),
        "departments/monitor/": ScreenCase(
            "admin", "departments/monitor/baseline-dept", "部署のモニタリング"
        ),
        "members": ScreenCase("admin", "members", "ユーザー管理"),
        "members/create": ScreenCase("admin", "members/create", "ユーザーを追加"),
        "members/manage/": ScreenCase("admin", f"members/manage/{person}", "ユーザーの管理"),
        "member-profile/": ScreenCase("admin", f"member-profile/{person}", "利用者のプロフィール"),
        "metadata": ScreenCase("admin", "metadata", "属性一覧"),
        "metadata/": ScreenCase("admin", "metadata/edit/baseline-kind", "メタデータ項目の設定"),
        "metrics": ScreenCase("admin", "metrics", "メトリクス"),
        "notifications/create": ScreenCase("admin", "notifications/create", "利用者に通知を送る"),
        "projects": ScreenCase("admin", "projects", "プロジェクト一覧"),
        "projects/": ScreenCase("admin", "projects/detail/finance", "プロジェクトの詳細"),
        "projects/create": ScreenCase("admin", "projects/create", "プロジェクトの作成"),
        "projects/edit/": ScreenCase("admin", "projects/edit/finance", "プロジェクトの編集"),
        "projects/member/": ScreenCase("admin", "projects/member/finance", "プロジェクトの所属設定"),
        "projects/monitor/": ScreenCase(
            "leader", "projects/monitor/finance", "プロジェクトのモニタリング"
        ),
        "tasks": ScreenCase("admin", "tasks", "タスクボード", QUESTION),
        "tasks/": ScreenCase("admin", f"tasks/INQ-{INQUIRY}", "タスク詳細", QUESTION),
        "workspace": ScreenCase("admin", "workspace", "部署一覧"),
    }
