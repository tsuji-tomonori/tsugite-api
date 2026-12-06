"""登録済みの作成画面と中止時の受入対象のずれを検出する。"""

from packages.tools.design.creation_requirements import FORMS
from packages.tools.design.screens import frontend_registry


def test_creation_routes_have_cancellation_cases():
    """固定の作成ルートが増減したとき、一覧の親と必須の中止ケースの対応漏れを検出する。"""
    with frontend_registry() as registry:
        routes = {
            path: screen.parent
            for path, screen in registry.screens().items()
            if path.endswith("/create")
        }
    expected = {f"{form.route}/create": form.route for form in FORMS}
    assert len(expected) == len(FORMS)
    assert routes == expected
