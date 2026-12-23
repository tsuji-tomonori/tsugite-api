"""現在のタスクに保存された順次審査の担当以外を補わない。"""

from collections.abc import Callable
from types import ModuleType
from typing import Any

from test_components import render


def test_next_task_stage_requires_matching_saved_order(
    portal_module: Callable[[str], ModuleType],
) -> None:
    """記録の不足や異なる段階では表示せず、最後の提供者だけを最終担当とする。"""
    view = portal_module("components.task_detail")
    stage = {"node": 0, "reviewer": "unit/scene-review"}
    evidence = {"steps": ["unit/scene-review", "provider"], "decisions": []}

    def displayed(
        application: dict[str, Any], task: dict[str, Any] | None = None, status: str = "pending"
    ) -> str:
        row = {"application": application, "status": status}
        return str(
            render(view._next_saved_access_stage, row, stage if task is None else task)[1].toxml()
        )

    assert "次の承認担当　第2段階　提供プロジェクトのメンバー" in displayed(evidence)
    assert "提供者が最終承認すると利用を開始できます。" in displayed(evidence)
    longer = displayed({**evidence, "steps": [*evidence["steps"], "admin"]})
    assert "次の承認担当" in longer and "最終承認すると" not in longer
    assert "最終承認すると" not in displayed({**evidence, "steps": ["unit/scene-review", "admin"]})
    for missing in (
        {},
        {**evidence, "flow": [{"reviewer": "provider"}]},
        {**evidence, "decisions": [{"actor": "leader"}]},
        {**evidence, "steps": ["unit/scene-review", ""]},
        {**evidence, "steps": ["unit/other", "provider"]},
        {**evidence, "steps": ["unit/scene-review"]},
    ):
        assert "次の承認担当" not in displayed(missing)
    assert "次の承認担当" not in displayed(evidence, {**stage, "node": None})
    assert "次の承認担当" not in displayed(evidence, status="approved")
