"""ワークスペースの依存宣言と実際のimportが、Verifyの選択条件に含まれることを確認する。"""

import ast
import os
import subprocess
import tomllib

import yaml
from packaging.requirements import Requirement

from packages.tools.ci import ci_scope as ci

from .dependencies import dependencies, source_module
from .project import ROOT, project_files


def test_workspace_dependency_changes_verify_consumers():
    """各パッケージの依存宣言から逆依存をたどり、変更元と利用側の単体テストを選ぶ。"""
    projects = {}
    for file in (ROOT / "packages").glob("*/pyproject.toml"):
        with file.open("rb") as stream:
            project = tomllib.load(stream)["project"]
        deps = list(project["dependencies"])
        for optional in project.get("optional-dependencies", {}).values():
            deps.extend(optional)
        projects[project["name"]] = (
            file.parent.relative_to(ROOT),
            {Requirement(dep).name for dep in deps},
        )

    suites = ci.configured_suites()
    for name, (directory, _) in projects.items():
        consumers = {name}
        while True:
            found = {key for key, (_, deps) in projects.items() if consumers.intersection(deps)}
            if found <= consumers:
                break
            consumers.update(found)
        expected = {(projects[key][0] / "tests").as_posix() for key in consumers}
        assert expected <= set(suites), f"{name}: pytestの収集対象に未登録 {expected - set(suites)}"
        flags = ci.affected((directory / "pyproject.toml").as_posix(), suites)
        assert expected <= flags and "full" not in flags, (name, expected, flags)


def test_imported_modules_verify_their_actual_consumers():
    """実装が他の配布単位から読み込むモジュールを解析し、変更時に利用側のテストが選ばれる。"""
    files = {}
    suites = ci.configured_suites()
    for path in project_files(ROOT / "packages", ".py"):
        relative = path.relative_to(ROOT)
        if "tests" in relative.parts:
            continue
        module = source_module(relative).removesuffix(".__init__")
        files[module] = relative
    for module, path in files.items():
        suite = f"packages/{path.parts[1]}/tests"
        package = module if path.name == "__init__.py" else module.rpartition(".")[0]
        for line, imported in dependencies(ast.parse((ROOT / path).read_bytes()), package):
            while imported and imported not in files:
                imported = imported.rpartition(".")[0]
            target = files.get(imported)
            if target is None or path.parts[:2] == target.parts[:2]:
                continue
            flags = ci.affected(target.as_posix(), suites)
            assert suite in flags, f"{path}:{line} が {target} を参照するため {suite} が必要"


def test_verify_skips_unrelated_packages_even_without_coverage(tmp_path):
    """PR説明・CSS・各層のテスト変更で、キャッシュがなくても無関係な層やCDKを起動しない。"""
    suites = ci.configured_suites()
    docs = [".github/pull_request_template.md", ".agents/skills/write-tsugite-pr/SKILL.md", "AGENTS.md"]
    plan = ci.select(docs, suites, tmp_path)
    assert not any(plan.values())
    assert ci.missing_parts(plan, suites, tmp_path) == []
    for suite in suites:
        plan = ci.select([suite + "/test_example.py"], suites, tmp_path)
        assert set(plan["suites"]) == {suite, ci.ARCHITECTURE}
        assert not any(plan[key] for key in ("full", "synth", "aws", "audit"))
    css = ci.select(["packages/frontend/public/ui.css"], suites, tmp_path)
    assert set(css["suites"]) == {ci.FRONTEND, ci.BROWSER, ci.ARCHITECTURE}
    assert not css["synth"] and not css["aws"]


def test_emulator_and_model_manifest_verify_deployment_inputs(tmp_path):
    """AWSエミュレーターは合成済みテンプレートを使い、モデル定義の変更はCDKの単体テストでも検証する。"""
    suites = ci.configured_suites()
    for path in (
        "packages/infra/cdk.json",
        "packages/model/src/manifest.json",
        "tests/e2e/aws/test_portal.py",
    ):
        plan = ci.select([path], suites, tmp_path)
        assert plan["aws"] and plan["synth"] and plan["chromium"], path
    assert ci.INFRA in ci.affected("packages/model/src/manifest.json", suites)


def test_workflow_runs_expensive_steps_only_for_selected_outputs():
    """Verifyが差分判定の出力を使い、対象外のCDK合成・AWS・ブラウザー・単体テストを起動しない。"""
    workflow = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8"))
    steps = {step["run"]: step.get("if") for step in workflow["jobs"]["test"]["steps"] if "run" in step}
    for command, output in {
        "task synth": "synth",
        "task audit": "audit",
        "task docs:infra:render": "synth",
    }.items():
        assert steps[command] == f"steps.scope.outputs.{output} == 'true'", command
    run_suites = "uv run --locked --all-packages python -m packages.tools.ci.ci_scope --run-suites"
    assert steps[run_suites] == "steps.scope.outputs.suites != '[]'"

    jobs = workflow["jobs"]
    assert (
        jobs["package"]["strategy"]["matrix"]["package"]
        == "${{ fromJSON(needs.plan.outputs.packages) }}"
    )
    assert {
        "plan",
        "formal",
        "package",
        "table-contracts",
        "http-contract",
        "emulator",
        "browser",
        "guide-preview",
        "static-types",
        "mutation",
    } == set(jobs["test"]["needs"])


def test_log_inventory_freshness_runs_when_its_inputs_change(tmp_path):
    """ログ一覧とその生成元の変更時に、再生成の直後にコミット済みの一覧と比較する。"""
    for path in (
        "docs/generated/log-events.md",
        "packages/tools/design/log_inventory.py",
        "packages/tools/design/effects.py",
        "packages/tools/design/generate.py",
        "packages/model/src/model_runtime.py",
    ):
        assert ci.select([path], ci.configured_suites(), tmp_path)["synth"], path
    workflow = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8"))
    steps = workflow["jobs"]["test"]["steps"]
    index = next(i for i, step in enumerate(steps) if step.get("run") == "task docs:infra:render")
    guard = steps[index + 1]
    assert guard["if"] == steps[index]["if"] == "steps.scope.outputs.synth == 'true'"
    assert guard["run"].splitlines() == [
        "git cat-file -e HEAD:docs/generated/log-events.md",
        "git diff --exit-code HEAD -- docs/generated/log-events.md",
    ]


def require_aggregate_job_success(job_name, variable, observation):
    """必須の並列ジョブが成功していない場合、集約コマンドを成功させない。"""
    workflow = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text(encoding="utf-8"))
    job = workflow["jobs"]["test"]
    message = f"[{observation}] {job_name}"
    assert job_name in job["needs"], message
    gate = next(step for step in job["steps"] if variable in step.get("env", {}))
    assert gate["env"][variable] == f"${{{{ needs.{job_name}.result }}}}", message
    assert gate["if"] == "${{ !cancelled() }}", message
    assert job.get("continue-on-error", False) is False, message
    assert gate.get("continue-on-error", False) is False, message
    for result in ("success", "failure", "skipped", "cancelled"):
        env = {
            **os.environ,
            "FORMAL_RESULT": "success",
            "GUIDE_RESULT": "success",
            "PLAN_RESULT": "success",
            "BROWSER_RESULT": "skipped",
            "BROWSER_SELECTED": "false",
            "AWS_SELECTED": "false",
            "EMULATOR_RESULT": "skipped",
            "MUTATION_RESULT": "success",
            "TYPES_RESULT": "skipped",
            "TYPES_SELECTED": "false",
            "TABLE_RESULT": "success",
            "HTTP_CONTRACT_RESULT": "success",
            "PACKAGES": "[]",
            "PACKAGE_RESULT": "skipped",
        }
        outcome = subprocess.run(["bash", "-e", "-c", gate["run"]], env={**env, variable: result})
        assert (outcome.returncode == 0) == (result == "success"), f"{message}: {result}"


def test_guide_preview_failure_blocks_the_aggregate_job():
    """試写が失敗、未実行、取り消しのいずれかなら、PRの検証成功にしない。"""
    require_aggregate_job_success("guide-preview", "GUIDE_RESULT", "guide-preview-required")


def test_http_contract_failure_blocks_the_aggregate_job():
    """HTTP契約検査の失敗・中断・未実行では集約を失敗にし、すべて合格したときだけ成功する。"""
    require_aggregate_job_success("http-contract", "HTTP_CONTRACT_RESULT", "http-contract-required")


def test_table_contract_failure_blocks_the_aggregate_job():
    """表の契約検査に失敗・中断・未実行があれば、集約の合格を許さない。"""
    require_aggregate_job_success("table-contracts", "TABLE_RESULT", "table-contract-required")


def test_verify_enforces_package_unit_coverage():
    """CIは単体テストの計測後にパッケージ別の行・分岐カバレッジを必須判定する。"""
    workflow = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text())
    steps = workflow["jobs"]["test"]["steps"]
    measure = next(i for i, step in enumerate(steps) if step.get("id") == "suites")
    gate = next(
        i
        for i, step in enumerate(steps)
        if step.get("run", "").endswith(" -m packages.tools.ci.unit_coverage")
    )
    assert measure < gate
    assert steps[gate]["if"] == steps[measure]["if"]
    assert not steps[gate].get("continue-on-error", False)


def test_release_policy_workflows():
    """本文編集、定期検証、デプロイで対応するコミットの検査と証跡を必要とする。"""

    def load(name):
        return yaml.load(
            (ROOT / ".github/workflows" / name).read_text(encoding="utf-8"), Loader=yaml.BaseLoader
        )

    verify = load("check.yml")
    gate = load("pr-gate.yml")
    main = load("main-quality.yml")
    deploy = load("deploy.yml")
    assert "edited" not in verify["on"]["pull_request"]["types"]
    assert "edited" in gate["on"]["pull_request"]["types"]
    assert gate["jobs"]["test"]["steps"][-1]["run"].endswith("verified_run.sh check.yml")
    assert main["on"]["push"]["branches"] == ["main"] and main["on"]["schedule"]
    assert set(main["jobs"]["baseline"]["needs"]) == {"plan", "measure", "browser"}
    assert main["jobs"]["baseline"]["if"] == "${{ !cancelled() }}"
    main_browser = main["jobs"]["browser"]
    assert main_browser["strategy"]["matrix"]["shard"] == ["0", "1", "2", "3", "4", "5"]
    assert main_browser["timeout-minutes"] == "35"
    assert main_browser["strategy"]["fail-fast"] == "false"
    assert any(
        step.get("run", "").endswith('ci_browser_shards --count 6 --index "$SHARD"')
        for step in main_browser["steps"]
    )
    steps = main["jobs"]["baseline"]["steps"]
    merge = next(i for i, step in enumerate(steps) if "--verify-collection" in step.get("run", ""))
    combine = next(i for i, step in enumerate(steps) if "--combine-main" in step.get("run", ""))
    validate = next(i for i, step in enumerate(steps) if "--validate-main-plan" in step.get("run", ""))
    download = next(i for i, step in enumerate(steps) if "download-artifact" in step.get("uses", ""))
    assert "if" not in steps[validate]
    assert validate < download < merge < combine
    assert steps[merge]["if"] == "needs.browser.result == 'success'"
    assert steps[merge]["run"].endswith(
        'ci_browser_shards --count 6 --merge "$SHARDS" --verify-collection'
    )
    assert main["jobs"]["mutation"]["uses"] == "./.github/workflows/mutation.yml"
    assert "failure()" in main["jobs"]["notify"]["if"]
    merge = next(
        step["run"] for step in deploy["jobs"]["verify-merge"]["steps"] if step.get("id") == "merge"
    )
    for required in (
        "$GITHUB_SHA^{tree}",
        "$PR_HEAD^{tree}",
        "verified_run.sh check.yml",
        "verified_run.sh pr-gate.yml",
        "verified_run.sh main-quality.yml push",
    ):
        assert merge.index(required) < merge.index('echo "merged=true"')
    assert "deployed-e2e" in deploy["jobs"]["notify"]["needs"]


def test_browser_shards_are_required_before_acceptance():
    """ブラウザー分割を同じ先端で実行し、全組の合算後に必須項目と要件別証跡を判定する。"""
    jobs = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text())["jobs"]
    browser = jobs["browser"]
    assert browser["strategy"]["matrix"]["shard"] == [0, 1, 2, 3, 4, 5]
    assert browser["timeout-minutes"] == 35
    assert any(
        'ci_browser_shards --count 6 --index "$SHARD"' in step.get("run", "")
        for step in browser["steps"]
    )
    assert browser["strategy"]["fail-fast"] is False
    assert "browser" in jobs["test"]["needs"]
    steps = jobs["test"]["steps"]
    merge = next(
        i for i, step in enumerate(steps) if "ci_browser_shards --count 6 --merge" in step.get("run", "")
    )
    labels = next(i for i, step in enumerate(steps) if "--browser-report" in step.get("run", ""))
    acceptance = next(
        i for i, step in enumerate(steps) if "requirement_evidence --plan" in step.get("run", "")
    )
    guide = next(
        i
        for i, step in enumerate(steps)
        if "test_guide_coverage artifacts/tests-e2e-browser.xml" in step.get("run", "")
    )
    assert merge < labels < guide < acceptance
    assert "--verify-collection" in steps[merge]["run"]
    assert steps[guide]["if"] == steps[merge]["if"]
    assert steps[merge]["if"] == steps[labels]["if"] == "needs.browser.result == 'success'"
    assert not steps[merge].get("continue-on-error", False)


def test_native_cache_and_backend_parallelism_keep_required_checks():
    """コンパイルキャッシュの有無によらず合成・AWS検証を実行し、バックエンド単体を独立ジョブで一度だけ実行する。"""
    jobs = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text())["jobs"]
    assert jobs["emulator"]["if"] == "needs.plan.outputs.aws == 'true'", "[aws-cache-job-selected]"
    emulator = jobs["emulator"]["steps"]
    restore = next(
        i for i, step in enumerate(emulator) if step.get("uses", "").startswith("actions/cache@")
    )
    synth = next(
        i
        for i, step in enumerate(emulator)
        if step.get("run") == "task setup synth browser:install emulator:install"
    )
    assert restore < synth
    assert emulator[restore]["with"]["path"] == "${{ runner.temp }}/tsugite-ccache/"
    assert "hashFiles(" in emulator[restore]["with"]["key"]
    assert "restore-keys" not in emulator[restore]["with"]
    assert "if" not in emulator[synth]
    aws_steps = [
        (step["run"], step.get("if"))
        for step in emulator[synth + 1 :]
        if step.get("run", "").startswith("task test:aws")
    ]
    assert aws_steps == [
        ("task test:aws", "needs.plan.outputs.aws_portal_only != 'true'"),
        ("task test:aws -- -k test_cognito_browser", "needs.plan.outputs.aws_portal_only == 'true'"),
    ], "[aws-cache-does-not-skip-required-tests]"
    assert ci.BACKEND in ci.parallel_packages()
    package = next(
        step for step in jobs["package"]["steps"] if "ci_coverage_parts" in step.get("run", "")
    )
    assert 'if [[ "$PACKAGE" == backend ]]; then' in package["run"]
    assert (
        "uv run --locked --all-packages python packages/tools/packaging/build_frontend.py"
        in package["run"]
    )
    assert (
        "uv run --locked --all-packages python -m packages.tools.ci.ci_coverage_parts" in package["run"]
    )
    assert "package" in jobs["test"]["needs"]
