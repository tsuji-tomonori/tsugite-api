"""タスクと配備設定の変更が開発者向けの入口に反映されることを確認する。"""

import pytest

from packages.tools.design.entrypoints import entrypoints


def test_entrypoints_follow_workflow_changes(tmp_path):
    """Task の導入版と環境別の変数・シークレットをワークフローの値で掲載する。"""
    (tmp_path / "Taskfile.yml").write_text("tasks: {setup: {}, demo: {}}")
    workflows = tmp_path / ".github/workflows"
    workflows.mkdir(parents=True)
    (workflows / "check.yml").write_text(
        "jobs: {test: {steps: [{run: 'uv tool install go-task-bin==9.0'}]}}"
    )
    (workflows / "ship.yaml").write_text(
        "name: Ship\njobs:\n  ship:\n    environment: {name: staging}\n"
        "    env: {REGION: '${{ vars.NEW_REGION }}', TOKEN: \"${{ secrets['NEW_TOKEN'] }}\"}\n"
    )
    (workflows / "recovery-drill.yml").write_text(
        "name: 復旧演習\non:\n  workflow_dispatch:\n    inputs:\n"
        "      scenario: {options: [preflight, release-rollback, logical-restore]}\n"
        "jobs: {rehearse: {environment: recovery-drill}}\n"
    )
    pages = entrypoints(tmp_path)
    assert "uv tool install go-task-bin==9.0\ntask setup\ntask demo" in pages["README.md"]
    assert "| `staging` | `NEW_REGION` | `NEW_TOKEN` | [Ship]" in pages["deploy/README.md"]
    assert "Actions → 復旧演習 → Run workflow" in pages["deploy/README.md"]
    (tmp_path / "Taskfile.yml").write_text("tasks: {setup: {}}")
    with pytest.raises(ValueError, match="demo"):
        entrypoints(tmp_path)
