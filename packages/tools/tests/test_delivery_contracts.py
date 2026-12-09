"""コミットフックが規約に沿った件名を許可し、規約外の件名を理由付きで拒否する。"""

import shutil
import subprocess
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from packages.tools.testing import mutation_test

ROOT = Path(__file__).resolve().parents[3]


def test_commit_message_hook(tmp_path: Path) -> None:
    """コミットフックが規約に沿った件名を許可し、規約外の件名を理由付きで拒否する。"""
    for folder in (".githooks", "packages/tools/vendor/git-secrets"):
        shutil.copytree(ROOT / folder, tmp_path / folder)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    message = tmp_path / "COMMIT_EDITMSG"
    for subject, allowed in (("test(api): 申請を検証", True), ("変更しました", False)):
        message.write_text(subject + "\n", encoding="utf-8")
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=.githooks", "hook", "run", "commit-msg", "--", message.name],
            cwd=tmp_path,
            capture_output=True,
        )
        assert (result.returncode == 0) == allowed
        if not allowed:
            assert b"Conventional Commits" in result.stderr


def test_merge_deploy_workflow() -> None:
    """mainへのマージを検証した後だけOIDCで配備し、PRでは検証を実行する。"""
    import yaml

    def workflow(name: str) -> dict[str, Any]:
        source = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
        data: dict[str, Any] = yaml.load(source, Loader=yaml.BaseLoader)
        return data

    verify = workflow("check.yml")
    cd = workflow("deploy.yml")
    assert verify["on"]["pull_request"]["branches"] == ["main"]
    assert cd["on"] == {"push": {"branches": ["main"]}}
    deploy = cd["jobs"]["deploy"]
    assert deploy["environment"] == "main" and deploy["permissions"]["id-token"] == "write"
    assert (
        deploy["needs"] == "verify-merge"
        and "needs.verify-merge.outputs.merged == 'true'" in deploy["if"]
    )
    steps = deploy["steps"]
    auth = next(
        i for i, step in enumerate(steps) if "configure-aws-credentials@" in step.get("uses", "")
    )
    assert steps[auth]["with"]["role-to-assume"] == "${{ vars.AWS_DEPLOY_ROLE_ARN }}"
    assert any(
        "packages.tools.operations.manage deploy" in step.get("run", "") for step in steps[auth + 1 :]
    )


def test_mutation_verdict() -> None:
    """変異後のアサーション失敗を検出に数え、収集エラーやスキップを検出件数から除く。"""

    def case(tag: str) -> ElementTree.Element:
        element = ElementTree.Element("testcase")
        ElementTree.SubElement(element, tag)
        return element

    assert mutation_test.detected(1, [case("failure")])
    assert not mutation_test.detected(0, [case("skipped")])
    assert not mutation_test.detected(1, [case("error"), case("failure")])
    assert not mutation_test.detected(2, [case("failure")])


def test_mutation_matches_failed_observation() -> None:
    """同じ業務テストでも期待した観測点だけを検出とし、別の理由・対象・未実行を拒否する。"""
    target = "test_flow.py::test_review[final]"
    point = "publication.approve.history"
    for node, reason, tag, expected in (
        (target, f"AssertionError: [{point}]", "failure", True),
        (target, "AssertionError: [publication.status]", "failure", False),
        (target, "", "failure", False),
        (target + "-other", f"AssertionError: [{point}]", "failure", False),
        (target, f"AssertionError: [{point}]", "error", False),
        (target, "", "skipped", False),
    ):
        case = ElementTree.Element("testcase")
        properties = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(properties, "property", name="nodeid", value=node)
        ElementTree.SubElement(case, tag, message=reason)
        assert mutation_test.detected(1, [case], target, point) is expected
    assert not mutation_test.detected(1, [], target, point)


def test_release_tags_record_published_commit(tmp_path, request):
    """配備元のコミットに関数別タグを作り、再実行と既存タグの衝突を区別する。"""
    import json
    import os

    import yaml

    workflow = yaml.safe_load((ROOT / ".github/workflows/deploy.yml").read_text())
    job = workflow["jobs"]["release-tags"]
    assert job["needs"] == "deploy" and job["permissions"] == {"contents": "write"}
    command = job["steps"][0]["run"]
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/bin/bash\nset -eu\n"
        'if [[ "$2" == "--method" ]]; then\n'
        "  key=${6#ref=refs/tags/}; key=${key//\\//_}\n"
        '  test ! -e "$key" && echo "${8#sha=}" > "$key"\n'
        "else\n"
        '  key=${2#*/ref/tags/}; cat "${key//\\//_}"\nfi\n'
    )
    gh.chmod(0o755)
    sha = "a" * 40
    env = {
        **os.environ,
        "PATH": f"{tmp_path}:{os.environ['PATH']}",
        "GITHUB_REPOSITORY": "org/repo",
        "RELEASES": json.dumps({"backend": {"commit": sha, "version": "3"}}),
    }
    for _ in range(2):
        subprocess.run(
            ["bash", "-eu", "-o", "pipefail", "-c", command], cwd=tmp_path, env=env, check=True
        )
    ref = tmp_path / "lambda_backend_v3"
    assert ref.read_text().strip() == sha
    ref.write_text("b" * 40)
    result = subprocess.run(["bash", "-eu", "-c", command], cwd=tmp_path, env=env)
    assert result.returncode != 0 and ref.read_text() == "b" * 40
    request.node.user_properties.append(
        ("measurement", "lambda/backend/v3 の作成・再実行に成功し、異なるコミットへの付け替えを拒否")
    )
