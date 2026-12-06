"""一覧から開く作成画面の中止条件と受入対象を定義する。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Creation:
    route: str
    menu: str
    entry: str
    persona: str
    collection: str


FORMS = (
    Creation("keys", "APIキー", "APIキーを作成", "consumer", "/keys"),
    Creation("members", "ユーザー管理", "ユーザーを追加", "admin", "/members"),
    Creation("notifications", "通知", "利用者に通知を送る", "admin", "/notifications"),
    Creation("inquiries", "問い合わせ", "新しい問い合わせ", "consumer", "/inquiries"),
    Creation("departments", "部署", "部署を作成", "admin", "/workspace"),
    Creation("projects", "プロジェクト", "プロジェクトを作成", "admin", "/workspace"),
    Creation("alerts", "アラート", "利用件数のアラートを設定", "provider", "/alerts"),
)
IDENTIFIER = "REQ-098"
ACCEPTANCE = "tests/e2e/browser/test_cancel_creation.py::test_cancel_creation"


def render() -> str:
    rows = [f"| `{f.route}/create` | {f.entry} | `GET /api{f.collection}` |" for f in FORMS]
    required = " ".join(f"`{f.route}`" for f in FORMS)
    return "\n".join(
        (
            "# **利用者**は、作成を中止したとき、**ポータル**の元の一覧で作業を再開できる",
            f"<!-- {IDENTIFIER} -->",
            "",
            "## 背景",
            "",
            "一覧を見ている利用者が作成を始めた後で、入力を取りやめることがある。",
            "",
            "## なぜ必要か",
            "",
            "未確定の招待や通知を相手に送らず、作成前の一覧で作業を再開するため。",
            "",
            "## 決めた方針",
            "",
            "<!-- AC-01 -->",
            "一覧から専用画面を開き、入力後にキャンセルすると元の一覧に戻る。"
            "作成要求を送らず、対象の保存状態と配信先の通知を維持する。",
            "",
            "> 実装検証 test_cancel_creation — 表示のみ：一覧と専用画面間の遷移を実ブラウザーで操作し、"
            "送信の有無・操作前後のAPI応答も照合する。",
            "",
            "### 受入テスト",
            "",
            "- 受入テスト `packages/tools/tests/test_creation_requirements.py::test_creation_routes_have_cancellation_cases`",
            f"- 受入テスト `{ACCEPTANCE}` / `cancelled-create.png`　必須条件 {required}",
            "",
            "| 専用画面 | 作成操作 | 前後で照合する一覧 |",
            "| --- | --- | --- |",
            *rows,
            "",
            "### 変更履歴",
            "",
            "- 2026-12-06 REQ-021 AC-04から移設。中止した作成の送信・保存と一覧への復帰を個別に検証する。",
            "",
        )
    )
