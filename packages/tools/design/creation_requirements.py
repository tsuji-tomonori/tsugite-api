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
ACCEPTANCE = "tests/e2e/browser/test_cancel_creation.py::test_cancel_creation"


def acceptance_details() -> str:
    rows = [f"| `{f.route}/create` | {f.entry} | `GET /api{f.collection}` |" for f in FORMS]
    required = " ".join(f"`{f.route}`" for f in FORMS)
    return "\n".join(
        (
            "- 受入テスト `packages/tools/tests/test_creation_requirements.py::test_creation_routes_have_cancellation_cases`",
            f"- 受入テスト `{ACCEPTANCE}` / `cancelled-create.png`　必須条件 {required}",
            "",
            "| 専用画面 | 作成操作 | 前後で照合する一覧 |",
            "| --- | --- | --- |",
            *rows,
            "",
            "### 変更履歴",
            "",
            "- 2026-12-28 AC-01 規則変更なし：並行撮影時の起動待ちに対応し、共通の試験用ポータルは30秒を上限に正常応答を待つ。起動前にプロセスが終了した場合は直ちに失敗とする。",
            "- 2026-12-28 規則変更なし：共通の受入試験で動画生成を指定した場合に限り、専用の架空DBを要求し、素材を通常の画面証跡から分離する。",
            "- 2026-12-26 AC-01 規則変更なし：作成画面に進む共通メニューとキャンセルの配置を更新し、各一覧へ戻るときの未送信を確認する。",
            "- 2026-12-14 規則変更なし：共通の画面証跡で認証欄を覆い、デモ録画専用タブを通常の証跡から除外する。",
            "- 2026-12-12 規則変更なし：受入試験の共通入口を左の目的別ナビにそろえる。移動先、業務操作とその結果の検証は従来どおりとする。",
            "- 2026-12-06 REQ-021 AC-04から移設。中止した作成の送信・保存と一覧への復帰を個別に検証する。",
        )
    )
