"""記事が引用する操作名を対応する画面実装に照合し、条件と表示結果の取り違えを検出する。"""

import ast
import re
from functools import cache

from packages.frontend.src.web_app.content.guide_content import BY_ID, GUIDES, QUICK_STARTS
from tests.architecture.core.project import ROOT

# 各記事で利用する業務画面・操作。画面名と共通部品の文言も実装から読み取る。
CREDENTIALS = ("pages/consumer/keys", "components/credential_views")
WORKSPACE = (
    "pages/organization/workspace",
    "pages/organization/projects",
    "pages/organization/departments",
    "components/workspace_views",
)
SCREENS = {
    "apply": (
        "pages/discover/catalog",
        "components/catalog",
        "components/application",
        "components/api_docs",
        "components/listing_detail",
        "components/requests",
    ),
    "status": ("components/requests", "components/request_progress"),
    "credential": CREDENTIALS,
    "keys": CREDENTIALS,
    "invoke": ("components/api_docs", "components/requests"),
    "publish": (
        "pages/provider/inventory",
        "components/listing_editor",
        "components/listing_detail",
        "components/requests",
    ),
    "visibility": ("components/listing_detail", "actions/listing_detail"),
    "review": ("components/requests",),
    "operations": ("components/operation_views",),
    "member": ("pages/organization/members", "components/members", "actions/members"),
    "organization": (*WORKSPACE, "components/workspace_members"),
    "limits": (*WORKSPACE, "components/credential_views"),
    "logs": (
        "pages/consumer/access_logs",
        "pages/organization/audit_logs",
        "components/activity_filters",
    ),
    "edit": (
        "pages/provider/inventory",
        "components/listing_editor",
        "components/listing_detail",
        "actions/listing_editor",
    ),
    "notice": ("pages/tasks/notifications", "components/notifications", "actions/notifications"),
    "metrics": ("pages/organization/metrics", "components/metrics", "components/activity_filters"),
    "alerts": ("pages/organization/alerts", "components/alerts"),
    "rotate": CREDENTIALS,
    "audit": ("pages/organization/operation_history", "components/audit", "components/list_layout"),
    "suspend": (*WORKSPACE, "components/workspace"),
}


@cache
def screen_literals(module: str) -> set[str]:
    path = ROOT / "packages/frontend/src/web_app" / module
    source = (path / "__init__.py" if path.is_dir() else path.with_suffix(".py")).read_text()
    return {
        node.value.strip()
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def test_all_guide_references_match_their_screens():
    """全記事の本文・結果・クイックスタートにある引用名を実装または実画面で照合する同じ手順の赤枠に限定する。"""
    assert SCREENS.keys() == BY_ID.keys()
    for guide in GUIDES:
        labels = set().union(
            *(screen_literals(m) for m in (*SCREENS[guide.id], "content/portal_labels"))
        )
        quick_start = QUICK_STARTS[guide.role][1].get(guide.id, "")
        for text in (guide.prerequisite, guide.result, guide.caption, quick_start):
            assert set(re.findall("［([^］]+)］", text)) <= labels, (guide.id, text)
        for number, step in enumerate(guide.walkthrough, 1):
            quoted = set(re.findall("［([^］]+)］", step.instruction))
            assert quoted <= labels.union(step.targets), (guide.id, number, quoted - labels)


def test_guide_explains_review_outcomes_and_time_basis():
    """同じ画面に存在する理由欄や保存メッセージを取り違えたり、一覧の時刻をUTCと説明したりすると失敗する。"""
    review, revoke = BY_ID["review"].steps[1:]
    assert "［承認・却下理由］" in review and "［却下］" in review and "確認画面" in review
    assert revoke.index("［取消理由］") < revoke.index("［権限を取り消す］") < revoke.index("確認画面")
    result = BY_ID["edit"].result
    assert "下書きに戻った場合は［下書きを保存しました。仕様を確認して公開してください。］" in result
    assert "公開を維持した場合は［掲載内容を保存しました］" in result
    assert "集計とログ一覧は端末時刻" in BY_ID["metrics"].result
    assert "［日時指定（UTC）］の検索条件はUTC" in BY_ID["metrics"].result
    assert "記録時刻（端末時刻）" in BY_ID["audit"].steps[2]
    assert "一覧の記録時刻は端末時刻" in BY_ID["logs"].steps[2]
