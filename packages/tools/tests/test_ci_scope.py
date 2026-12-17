"""説明文のみの変更は既存の全体カバレッジを引き継ぎ、実行環境の準備を省ける。"""

import subprocess
from pathlib import Path

import pytest

from packages.tools.ci import ci_scope as ci

SUITES = [ci.AGENT, ci.MODEL, ci.BACKEND, ci.DATABASE, ci.FRONTEND, ci.INFRA, ci.BROWSER, ci.TOOLS]


def cached_report(folder):
    parts = folder / "coverage-parts"
    parts.mkdir()
    for suite in SUITES:
        (parts / ci.part_name(suite)).touch()
    (folder / "coverage.xml").touch()


def test_docs_reuse_complete_report(tmp_path):
    """説明文のみの変更は既存の全体カバレッジを引き継ぎ、実行環境の準備を省ける。"""
    cached_report(tmp_path)
    plan = ci.select(["README.md", "docs/design/portal.md"], SUITES, tmp_path)
    assert plan["reuse_xml"]
    assert not any(value for key, value in plan.items() if key != "reuse_xml")


def test_scene_evidence_validator_selects_the_browser_artifacts(tmp_path):
    """画面証跡を検査する処理の変更は、同じ版のブラウザー試験と画像を選ぶ。"""
    path = "tests/architecture/frontend/test_scene_coverage.py"
    plan = ci.select([path], [*SUITES, ci.ARCHITECTURE], tmp_path)
    assert set(plan["suites"]) == {ci.BROWSER, ci.ARCHITECTURE}
    assert plan["chromium"] and plan["frontend_build"]
    assert not plan["full"] and not plan["aws"]


def test_requirement_scope_includes_acceptance_suites(tmp_path, monkeypatch):
    """要件の受入層と同時変更を合わせ、参照不明や削除では全検証に戻す。"""
    monkeypatch.chdir(tmp_path)
    item = Path("docs/requirements/items/変更した要件.md")
    item.parent.mkdir(parents=True)
    item.write_text(
        "- 受入テスト `packages/infra/tests/test_stack.py::test_tags`\n"
        "- 受入テスト `tests/e2e/aws/test_resources.py::test_tags`\n",
        encoding="utf-8",
    )
    plan = ci.select([item.as_posix(), "packages/frontend/public/ui.css"], SUITES, tmp_path)
    assert set(plan["suites"]) == {ci.INFRA, ci.FRONTEND, ci.BROWSER}
    assert plan["aws"] and not plan["aws_portal_only"] and not plan["full"]
    for invalid in ("説明のみ", "- 受入テスト `unknown/test.py::test_x`"):
        item.write_text(invalid, encoding="utf-8")
        assert ci.select([item.as_posix()], SUITES, tmp_path)["full"]
    item.unlink()
    assert ci.select([item.as_posix()], SUITES, tmp_path)["full"]


def test_component_tests_and_mixed_changes(tmp_path):
    """単体テストの変更は該当層に絞り、複数層の変更は両方を選ぶ。"""
    cached_report(tmp_path)
    files = [
        "packages/frontend/tests/test_components.py",
        "packages/infra/tests/cloudformation_snapshot.json",
    ]
    plan = ci.select(files, SUITES, tmp_path)
    assert plan["types"]
    assert plan["suites"] == [ci.FRONTEND, ci.INFRA]
    assert not any(plan[key] for key in ("chromium", "synth", "audit", "aws", "frontend_build"))


def test_css_and_authentication_have_different_consumers(tmp_path):
    """CSSは画面の検証を行い、認証クライアントの変更ではCognitoの画面操作も確認する。"""
    cached_report(tmp_path)
    css = ci.select(["packages/frontend/public/ui.css"], SUITES, tmp_path)
    assert css["suites"] == [ci.FRONTEND, ci.BROWSER]
    assert css["chromium"] and css["frontend_build"] and not css["aws"]
    auth = ci.select(["packages/frontend/src/web_app/apis/client.py"], SUITES, tmp_path)
    assert auth["aws_portal_only"] and auth["aws"] and auth["synth"]


def test_frontend_builder_runs_stylesheet_and_design_policy_tests(tmp_path):
    """画面のビルド処理を変えるとCSS解析とコード解析の規則も検査する。"""
    cached_report(tmp_path)
    suites = [*SUITES, ci.ARCHITECTURE]
    (tmp_path / "coverage-parts" / ci.part_name(ci.ARCHITECTURE)).touch()
    plan = ci.select(["packages/tools/packaging/build_frontend.py"], suites, tmp_path)
    assert {ci.ARCHITECTURE, ci.FRONTEND, ci.BROWSER, ci.TOOLS} == set(plan["suites"])


def test_infra_and_aws_require_browser_and_assets(tmp_path):
    """インフラの実装変更ではCDK・監査・AWSの画面連携に必要な環境を用意する。"""
    cached_report(tmp_path)
    plan = ci.select(["packages/infra/src/stack.py"], SUITES, tmp_path)
    assert plan["suites"] == [ci.INFRA, ci.TOOLS]
    assert all(plan[key] for key in ("synth", "aws", "audit", "chromium"))
    assert not plan["aws_portal_only"]


def test_measured_source_invalidates_suites_that_executed_it(tmp_path):
    """計測対象コードの変更時は以前に実行行を記録した層も再計測する。"""
    cached_report(tmp_path)
    (tmp_path / "coverage-parts" / ci.part_name(ci.INFRA)).write_bytes(b"measured")
    plan = ci.select(["packages/database/src/tsugite_db/models/assets.py"], SUITES, tmp_path)
    assert set(plan["suites"]) == {ci.AGENT, ci.BACKEND, ci.DATABASE, ci.INFRA, ci.BROWSER, ci.TOOLS}
    assert plan["design"] and plan["types"] and plan["aws"]


def test_missing_coverage_never_becomes_a_partial_baseline(tmp_path):
    """保存結果がない層は比較元での補完対象にし、PRの実行対象とは区別する。"""
    plan = ci.select(["packages/frontend/tests/test_components.py"], SUITES, tmp_path)
    assert plan["suites"] == [ci.FRONTEND]
    assert set(ci.missing_parts(plan, SUITES, tmp_path)) == set(SUITES) - {ci.FRONTEND}
    cached_report(tmp_path)
    (tmp_path / "coverage-parts" / ci.part_name(ci.DATABASE)).unlink()
    plan = ci.select(["packages/frontend/tests/test_components.py"], SUITES, tmp_path)
    assert plan["suites"] == [ci.FRONTEND]
    assert ci.missing_parts(plan, SUITES, tmp_path) == [ci.DATABASE]


def test_unknown_or_shared_input_runs_all_checks(tmp_path):
    """未知の領域・依存ロック・CI定義を変更した場合は全検証を選ぶ。"""
    cached_report(tmp_path)
    for path in (
        "packages/new/code.py",
        "uv.lock",
        ".github/workflows/check.yml",
        "deploy/config/http.toml",
    ):
        plan = ci.select([path], SUITES, tmp_path)
        assert plan["full"] and plan["suites"] == SUITES
        assert plan["types"] and plan["audit"] and plan["aws"] and plan["design"]


def test_git_diff_includes_deleted_and_both_renamed_paths(tmp_path, monkeypatch):
    """日本語と空白を含むパスの移動と削除を移動元も含めて判定する。"""
    monkeypatch.chdir(tmp_path)

    def git(*args):
        subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args], check=True)

    git("init", "-q")
    old = Path("古い 名前.md")
    new = Path("移動先.md")
    removed = Path("削除.md")
    for path in (old, removed):
        path.write_bytes(b"test\n")
    git("add", ".")
    git("-c", "user.name=CI", "-c", "user.email=ci@example.invalid", "commit", "-qm", "base")
    old.rename(new)
    removed.unlink()
    git("add", "-A")
    git("-c", "user.name=CI", "-c", "user.email=ci@example.invalid", "commit", "-qm", "head")
    assert set(ci.changed_paths("HEAD^")) == {str(old), str(new), str(removed)}


def test_coverage_includes_all_runtime_layers_and_unexecuted_files(tmp_path, monkeypatch):
    """全領域の実行行と未実行行を区別し、未読込のモデルとインフラの入口も分母に含める。"""
    import json
    import os
    import sys

    sources = [
        "packages/backend/src/app/api.py",
        "packages/database/src/tsugite_db/session.py",
        "packages/frontend/src/web_app/app.py",
        "packages/infra/src/stack.py",
        "packages/infra/app.py",
        "packages/agent/src/worker.py",
        "packages/model/src/nested/inference.py",
    ]
    for name in [*sources, "packages/infra/tests/test_stack.py", "packages/infra/cdk.out/asset/copy.py"]:
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text("def run():\n    return 123\n")
    config = Path(ci.__file__).resolve().parents[3] / "pyproject.toml"
    command = [sys.executable, "-m", "coverage"]
    env = {**os.environ, "COVERAGE_FILE": str(tmp_path / ".coverage")}
    subprocess.run(
        [*command, "run", f"--rcfile={config}", sources[2]], cwd=tmp_path, env=env, check=True
    )
    subprocess.run([*command, "json", f"--rcfile={config}"], cwd=tmp_path, env=env, check=True)
    files = json.loads((tmp_path / "coverage.json").read_text())["files"]
    files = {Path(name).as_posix(): data for name, data in files.items()}
    assert set(files) == set(sources)
    assert files[sources[2]]["executed_lines"] == [1]
    assert files[sources[2]]["missing_lines"] == [2]
    assert all(files[name]["missing_lines"] == [1, 2] for name in sources if name != sources[2])
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("COVERAGE_FILE", env["COVERAGE_FILE"])
    report = tmp_path / "coverage.xml"
    ci.write_coverage_report(report)
    assert {entry.attrib["filename"] for entry in ci.ElementTree.parse(report).iter("class")} == set(
        sources
    )


def test_changed_screen_invalidates_only_suites_that_executed_it(tmp_path):
    """画面変更時はその画面を実行した別の層を再計測し、無関係な層の結果を再利用する。"""
    import json

    cached_report(tmp_path)
    screen = "packages/frontend/src/web_app/components/guide_views.py"
    for suite, files in [(ci.DATABASE, [screen]), (ci.INFRA, ["packages/infra/app.py"])]:
        part = tmp_path / "coverage-parts" / ci.part_name(suite)
        part.write_bytes(b"measured")
        part.with_suffix(".json").write_text(json.dumps(files))
    plan = ci.select([screen], SUITES, tmp_path)
    assert set(plan["suites"]) == {ci.FRONTEND, ci.DATABASE, ci.BROWSER}


def test_cache_requires_same_coverage_policy(tmp_path):
    """旧形式または異なる計測条件の結果は再利用せず、同じ条件の結果だけを使う。"""
    marker = tmp_path / ci.POLICY_FILE
    marker.parent.mkdir()
    assert not ci.compatible_coverage(tmp_path)
    marker.write_text("legacy")
    assert not ci.compatible_coverage(tmp_path)
    marker.write_text(ci.coverage_policy())
    assert ci.compatible_coverage(tmp_path)


def test_baseline_retry_requires_only_browser_timeouts(tmp_path):
    """比較元でブラウザーのタイムアウトだけが起きた場合に限り再計測する。"""
    from packages.tools.ci.check_coverage import only_browser_timeouts

    junit = tmp_path / "junit.xml"
    for elements, retry in [
        ("", False),
        ("<failure>playwright._impl._errors.TimeoutError</failure>", True),
        ("<failure>AssertionError</failure>", False),
        ("<failure>playwright._impl._errors.TimeoutError</failure><error/>", False),
    ]:
        junit.write_text(f"<testsuite><testcase>{elements}</testcase></testsuite>")
        assert only_browser_timeouts(junit) is retry


def test_agent_sources_select_agent_consumers_and_deployment_checks(tmp_path):
    """エージェントとモデルの変更で単体・API結合・構造・型・配布物の検査を選ぶ。"""
    cached_report(tmp_path)
    suites = [*SUITES, ci.ARCHITECTURE]
    (tmp_path / "coverage-parts" / ci.part_name(ci.ARCHITECTURE)).touch()
    for path, expected in (
        ("packages/agent/src/chat_retrieval.py", {ci.AGENT, ci.BACKEND, ci.BROWSER}),
        ("packages/model/src/decision.py", {ci.MODEL}),
        ("packages/model/src/manifest.json", {ci.MODEL}),
    ):
        plan = ci.select([path], suites, tmp_path)
        assert set(plan["suites"]) == expected | {ci.ARCHITECTURE, ci.INFRA}
        assert all(plan[key] for key in ("types", "aws", "synth", "audit"))
        assert not plan["full"]


def test_moved_agent_reuses_only_aggregate_baseline(monkeypatch):
    """移動前と同じ範囲の総カバレッジを比較に使い、古いパスのスイート別結果は再利用しない。"""
    from packages.tools.ci import check_coverage

    def download(repository, branch, sha, folder):
        base = Path(folder)
        marker = base / ci.POLICY_FILE
        marker.parent.mkdir()
        marker.write_text(check_coverage.coverage_policy(previous_agent_root="packages/agent/src/agent"))
        (base / "coverage.xml").write_text('<coverage lines-covered="9" lines-valid="10"/>')
        assert not ci.compatible_coverage(base)
        return True

    monkeypatch.setattr(check_coverage, "download_merged_coverage", download)
    assert check_coverage.merged_pr_coverage("owner/repo", "main", "sha") == 90


def test_lock_changes_follow_transitive_old_and_new_consumers():
    """間接依存の更新は利用パッケージに絞り、移動した依存は変更前と変更後の両方を検証する。"""
    from copy import deepcopy

    old = {
        "package": [
            {
                "name": "infra",
                "source": {"editable": "packages/infra"},
                "dependencies": [{"name": "cdk"}],
            },
            {"name": "frontend", "source": {"editable": "packages/frontend"}},
            {"name": "cdk", "source": {}, "dependencies": [{"name": "shared"}]},
            {"name": "shared", "source": {}, "version": "1"},
        ]
    }
    new = deepcopy(old)
    new["package"][3]["version"] = "2"
    assert ci.lock_projects(old, new) == {"packages/infra/pyproject.toml"}
    new["package"][2]["dependencies"] = []
    new["package"][1]["optional-dependencies"] = {"extra": [{"name": "shared"}]}
    assert ci.lock_projects(old, new) == {
        "packages/infra/pyproject.toml",
        "packages/frontend/pyproject.toml",
    }
    new["revision"] = 2
    assert ci.lock_projects(old, new) == {"uv.lock"}


def test_lambda_dependency_changes_select_the_audit(tmp_path):
    """Lambdaが使う各依存宣言と推移的なロック変更は、合成と監査の両方を選ぶ。"""
    for project in ("backend", "database", "agent", "sample_api", "model", "model/decision-model"):
        path = f"packages/{project}"
        package = {"name": project, "source": {"editable": path}, "dependencies": [{"name": "shared"}]}
        old = {"package": [package, {"name": "shared", "version": "1", "source": {}}]}
        new = {"package": [package, {"name": "shared", "version": "2", "source": {}}]}
        for changes in ([f"{path}/pyproject.toml"], ci.lock_projects(old, new)):
            plan = ci.select(changes, SUITES, tmp_path)
            assert plan["synth"] and plan["audit"], changes
    assert ci.select(["packages/model/decision-model/uv.lock"], SUITES, tmp_path)["audit"]
    assert not ci.select(["packages/backend/src/app/main.py"], SUITES, tmp_path)["audit"]


def test_main_remeasures_missing_parts_and_all_nightly(tmp_path, monkeypatch):
    """mainは同じ計測条件で索引もある層だけを引き継ぎ、定期検証は全層を実行する。"""
    monkeypatch.chdir(tmp_path)
    for name, value in {
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_REPOSITORY": "owner/project",
        "GITHUB_REF_NAME": "main",
        "GITHUB_SHA": "merged",
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(ci, "configured_suites", lambda: [ci.AGENT, ci.MODEL])
    outputs = {}
    monkeypatch.setattr(ci, "write_outputs", outputs.update)

    def download(repo, branch, sha, cache):
        assert (repo, branch, sha) == ("owner/project", "main", "merged")
        cached_report(cache)
        (cache / ci.POLICY_FILE).write_text(ci.coverage_policy())
        (cache / "coverage-parts" / ci.part_name(ci.AGENT)).with_suffix(".json").write_text("[]")
        return True

    monkeypatch.setattr(ci, "download_merged_coverage", download)
    ci.main_suites()
    assert outputs == {"suites": [ci.MODEL], "browser": False, "reused": True}
    assert (ci.PARTS / ci.part_name(ci.AGENT)).is_file()
    monkeypatch.setattr(ci, "compatible_coverage", lambda _: False)
    ci.main_suites()
    assert outputs == {"suites": [ci.AGENT, ci.MODEL], "browser": False, "reused": False}
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setattr(ci, "download_merged_coverage", lambda *args: pytest.fail("定期検証で再利用"))
    ci.main_suites()
    assert outputs == {"suites": [ci.AGENT, ci.MODEL], "browser": False, "reused": False}


def test_template_plan_includes_canonical_acceptance(tmp_path, monkeypatch):
    """テンプレートだけの差分でも正本が指定する受入層を実行し、AWS試験を限定しない。"""
    import json

    cached = tmp_path / "cache"
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "outputs"))
    monkeypatch.setenv("GITHUB_REPOSITORY", "example/project")
    monkeypatch.setenv("BASE_BRANCH", "main")
    monkeypatch.setattr(
        ci, "scope_inputs", lambda _: ("abc", [".github/pull_request_template.md"], SUITES, cached)
    )
    monkeypatch.setattr(ci, "download_merged_coverage", lambda *args: False)
    from packages.tools.testing import requirement_evidence as evidence

    checks = [evidence.Check("a", suite, "") for suite in (ci.FRONTEND, evidence.AWS)]
    monkeypatch.setattr(evidence, "catalog", lambda root, suites: ({"要件": checks}, []))
    ci.inspect_base("abc")
    ci.plan("abc")
    result = json.loads((ci.ARTIFACTS / "ci-plan.json").read_text())
    assert result["documents"] and result["suites"] == [ci.FRONTEND]
    assert all(result[key] for key in ("setup", "coverage", "chromium", "aws", "synth"))
    assert not result["aws_portal_only"]
    lines = (tmp_path / "outputs").read_text().splitlines()
    assert any(line.startswith("missing=") for line in lines) and "coverage_base=abc" in lines


def test_parallel_package_reports_are_combined_without_rerunning(tmp_path, monkeypatch):
    """独立ジョブで取得したパッケージのJUnitとカバレッジを再実行せず全体に合算する。"""
    import json

    monkeypatch.chdir(tmp_path)
    ci.PARTS.mkdir(parents=True)
    suites = [ci.AGENT, ci.MODEL, ci.BACKEND, ci.DATABASE, ci.SAMPLE_API, ci.TOOLS]
    packages = [Path(suite).parent.name for suite in suites if suite in ci.parallel_packages()]
    assert packages == ["agent", "model", "backend", "database", "sample_api"]
    (ci.ARTIFACTS / "ci-plan.json").write_text(json.dumps({"packages": packages, "suites": suites}))
    for suite in suites:
        name = ci.part_name(suite)
        (ci.PARTS / name).write_bytes(b"coverage")
        (ci.ARTIFACTS / name).with_suffix(".xml").write_text(f'<testsuite name="{suite}"/>')
    remaining, commands = [], []
    monkeypatch.setattr(ci, "run_parts", remaining.extend)
    monkeypatch.setattr(ci, "configured_suites", lambda: suites)
    monkeypatch.setattr(ci.subprocess, "run", lambda args, check: commands.append(args))
    monkeypatch.setattr(ci, "write_coverage_report", lambda path: None)
    ci.run_suites()
    assert remaining == [ci.TOOLS], "[backend-unit-single-worker]"
    assert commands[0][-len(suites) :] == [str(ci.PARTS / ci.part_name(suite)) for suite in suites]
    report = ci.ElementTree.parse(ci.ARTIFACTS / "junit.xml")
    assert [row.attrib["name"] for row in report.iter("testsuite")] == suites


def test_git_hook_fixture_scope(tmp_path):
    """フック用リポジトリの生成処理を変えるとフックとツールの回帰テストを選ぶ。"""
    plan = ci.select(["packages/tools/testing/create_git_hook_fixture.sh"], SUITES, tmp_path)
    assert plan["hooks"] and plan["suites"] == [ci.TOOLS] and not plan["full"]


def test_shared_build_and_runtime_changes_select_consumers():
    """計測器、共有ログ、ビルドや検証ツールの変更が必要な消費側の検証を選ぶ。"""
    cases = {
        "tests/e2e/browser/conftest.py": ci.FULL,
        "packages/tools/testing/mutation_test.py": {ci.TOOLS},
        "packages/tools/design/infra_translate.py": {ci.TOOLS, "infra_design"},
        "packages/logging/src/tsugite_logging/__init__.py": {
            "packages/logging/tests",
            ci.FRONTEND,
            ci.BROWSER,
            "design",
            ci.API_AUTH,
            ci.BACKEND,
            ci.AGENT,
            ci.MODEL,
            ci.SAMPLE_API,
            ci.INFRA,
            ci.TOOLS,
            "types",
            "aws",
            "aws_portal",
        },
        "packages/frontend/pyproject.toml": {ci.FRONTEND, ci.BROWSER, ci.TOOLS, "aws_portal", "types"},
        "packages/agent/pyproject.toml": {
            ci.API_AUTH,
            ci.AGENT,
            ci.BACKEND,
            ci.BROWSER,
            ci.INFRA,
            ci.TOOLS,
            "types",
            "audit",
            "aws",
        },
        "packages/tools/testing/compare_decision_types.py": {ci.TOOLS, "types"},
        "packages/tools/pyproject.toml": {ci.TOOLS},
        "tests/e2e/pyproject.toml": {ci.BROWSER, "aws"},
        "packages/tools/testing/test_report.py": {ci.BROWSER, "aws"},
    }
    for path, required in cases.items():
        assert ci.affected(path, SUITES) == required, path


def test_partial_browser_result_blocks_aggregation(tmp_path, monkeypatch):
    """ブラウザーの失敗は集約前に拒否し、成功した並列スイートのJUnitを一度だけ統合する。"""
    import json
    from unittest.mock import Mock
    from xml.etree import ElementTree

    monkeypatch.chdir(tmp_path)
    ci.ARTIFACTS.mkdir()
    (ci.ARTIFACTS / "ci-plan.json").write_text(json.dumps({"suites": [ci.BROWSER], "packages": []}))
    part = (ci.ARTIFACTS / ci.part_name(ci.BROWSER)).with_suffix(".xml")
    part.write_text('<testsuite><testcase name="test_board"/></testsuite>')
    run = Mock()
    combine = Mock()
    monkeypatch.setattr(ci, "run_parts", run)
    monkeypatch.setattr(ci, "combine_coverage", combine)
    monkeypatch.setenv("BROWSER_JOB_RESULT", "failure")
    with pytest.raises(ValueError, match="完了していません"):
        ci.run_suites()
    combine.assert_not_called()
    monkeypatch.setenv("BROWSER_JOB_RESULT", "success")
    ci.run_suites()
    run.assert_called_once_with([])
    combine.assert_called_once_with()
    assert [
        case.get("name") for case in ElementTree.parse(ci.ARTIFACTS / "junit.xml").iter("testcase")
    ] == ["test_board"]


def test_invalid_acceptance_reference_stops_plan(tmp_path, monkeypatch):
    """受入テストの参照先が存在しない場合は実行計画を作らない。"""
    monkeypatch.chdir(tmp_path)
    items = Path("docs/requirements/items")
    items.mkdir(parents=True)
    (items / "未登録.md").write_text("- 受入テスト `packages/tools/tests/test_absent.py::test_case`\n")
    with pytest.raises(ValueError, match="test_absent"):
        ci.acceptance_plan([], SUITES, tmp_path)
    assert ci.missing_parts({"suites": []}, SUITES, tmp_path) == []


def test_main_plan_validation_catches_malformed_outputs_and_unexpected_job_results(monkeypatch):
    """集約は欠落や不正な値、選択外の実行や選択済みのスキップを合格にしない。"""
    selected = {
        "GITHUB_EVENT_NAME": "schedule",
        "MAIN_PLAN_RESULT": "success",
        "MAIN_MEASURE_RESULT": "success",
        "MAIN_BROWSER_RESULT": "success",
        "MAIN_SUITES": '["packages/agent/tests"]',
        "MAIN_BROWSER": "true",
        "MAIN_REUSED": "false",
    }
    baseline_changes = {
        "GITHUB_EVENT_NAME": "push",
        "MAIN_MEASURE_RESULT": "skipped",
        "MAIN_BROWSER_RESULT": "skipped",
        "MAIN_SUITES": "[]",
        "MAIN_BROWSER": "false",
        "MAIN_REUSED": "true",
    }
    monkeypatch.setattr(ci, "configured_suites", lambda: [ci.AGENT, ci.BROWSER])
    for case in (selected, {**selected, **baseline_changes}):
        for key, value in case.items():
            monkeypatch.setenv(key, value)
        ci.validate_main_plan()
        for key, value in (
            ("MAIN_PLAN_RESULT", "failure"),
            ("MAIN_SUITES", ""),
            ("MAIN_SUITES", "[{}]"),
            ("MAIN_SUITES", '["packages/agent/tests","packages/agent/tests"]'),
            ("MAIN_BROWSER", '"true"'),
            ("MAIN_REUSED", "3"),
            ("MAIN_MEASURE_RESULT", "failure"),
            ("MAIN_BROWSER_RESULT", "cancelled"),
            ("MAIN_BROWSER_RESULT", "skipped" if case == selected else "success"),
            ("MAIN_MEASURE_RESULT", "skipped" if case == selected else "success"),
        ):
            with monkeypatch.context() as change:
                change.setenv(key, value)
                with pytest.raises(ValueError, match="mainの測定計画|Expecting value"):
                    ci.validate_main_plan()
