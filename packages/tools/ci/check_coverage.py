"""プルリクエストの対象ブランチで有効な行カバレッジの規則を検証する。"""

import hashlib
import json
import os
import subprocess
import sys
import tomllib
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from xml.etree import ElementTree

BASELINE_ARTIFACT = "line-coverage"
ROOT = Path(__file__).resolve().parents[3]
POLICY_FILE = Path("coverage-parts/policy.sha256")
BROWSER_FIXTURE = Path("tests/e2e/browser/conftest.py")
BROWSER_TRACE = Path("tests/support/pyodide_trace.py")


def coverage_policy(
    browser_fixture=None, *, previous_agent_root=None, legacy_comments=False, directories=None
):
    with (ROOT / "pyproject.toml").open("rb") as file:
        config = tomllib.load(file)["tool"]["coverage"]
    # 比較元のコミットでも移動前のエージェントを同じ範囲で計測する。
    if previous_agent_root:
        roots = config["run"]["source"]
        roots.remove("packages/model/src")
        roots[roots.index("packages/agent/src")] = previous_agent_root
    if directories is not None:
        roots = config["run"]["source"]
        config["run"]["source"] = [root for root in roots if root in directories]
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode())
    if browser_fixture is None:
        browser_fixture = (ROOT / BROWSER_FIXTURE).read_text(encoding="utf-8")
    browser_trace = (ROOT / BROWSER_TRACE).read_text(encoding="utf-8")
    for source in (browser_fixture, browser_trace):
        if legacy_comments:
            # 旧版は同じ説明をコメントにも併記していた。計測器の残りのバイト列も照合する。
            first = source.partition("\n")[0]
            if first.startswith('"""') and first.endswith('"""'):
                source = f"# {first[3:-3]}\n{source}"
        digest.update(source.encode())
    return digest.hexdigest()


def compatible_coverage(folder):
    marker = Path(folder) / POLICY_FILE
    return marker.is_file() and marker.read_text().strip() == coverage_policy()


def github_json(endpoint, *query_args):
    return json.loads(
        subprocess.check_output(
            ["gh", "api", "--method", "GET", endpoint, *query_args],
            encoding="utf-8",
        ),
        parse_float=Fraction,
    )


def line_coverage(path):
    report = ElementTree.parse(path).getroot()
    covered = int(report.attrib["lines-covered"])
    total = int(report.attrib["lines-valid"])
    if not 0 <= covered <= total or total == 0:
        raise ValueError(f"Invalid line counts in {path}: {covered}/{total}")
    return Fraction(covered * 100, total)


def download_merged_coverage(repository, branch, sha, folder):
    runs = github_json(
        f"repos/{repository}/actions/runs",
        "-f",
        f"branch={branch}",
        "-f",
        f"head_sha={sha}",
        "-f",
        "status=success",
        "-f",
        "per_page=100",
    )["workflow_runs"]
    for run in runs:
        if (
            run["path"] == ".github/workflows/main-quality.yml"
            and run["event"] in {"push", "schedule", "workflow_dispatch"}
            and download_artifact(repository, run["id"], folder)
        ):
            return True
    pulls = github_json(f"repos/{repository}/commits/{sha}/pulls")
    base_tree = github_json(f"repos/{repository}/git/commits/{sha}")["tree"]["sha"]
    for pull in pulls:
        if not (
            pull["merged_at"]
            and pull["merge_commit_sha"] == sha
            and pull["base"]["ref"] == branch
            and pull["base"]["repo"]["full_name"] == repository
        ):
            continue

        head = pull["head"]["sha"]
        if github_json(f"repos/{repository}/git/commits/{head}")["tree"]["sha"] != base_tree:
            continue

        # GitHubのstatus=success絞り込みでは、成功済みのVerifyが落ちる場合がある。
        # 同じ先端の対象ワークフローを取得して、最新の完了状態をこちらで判定する。
        result = github_json(
            f"repos/{repository}/actions/workflows/check.yml/runs",
            "-f",
            f"head_sha={head}",
            "-f",
            "event=pull_request",
            "-f",
            "per_page=100",
        )
        latest = max(
            (
                run
                for run in result["workflow_runs"]
                if run.get("head_sha") == head
                and run.get("event") == "pull_request"
                and run.get("path") == ".github/workflows/check.yml"
            ),
            key=lambda run: run["id"],
            default=None,
        )
        if (
            latest is not None
            and latest.get("status") == "completed"
            and latest.get("conclusion") == "success"
            and download_artifact(repository, latest["id"], folder)
        ):
            return True
    return False


def download_artifact(repository, run_id, folder):
    artifacts = github_json(
        f"repos/{repository}/actions/runs/{run_id}/artifacts", "-f", f"name={BASELINE_ARTIFACT}"
    )["artifacts"]
    if not any(item["name"] == BASELINE_ARTIFACT and not item["expired"] for item in artifacts):
        return False
    subprocess.run(
        [
            "gh",
            "run",
            "download",
            str(run_id),
            "--name",
            BASELINE_ARTIFACT,
            "--dir",
            str(folder),
            "--repo",
            repository,
        ],
        check=True,
    )
    return True


def compatible_baseline(folder, sha):
    if compatible_coverage(folder):
        return True
    # 階層付き画面を導入する前の成果物。計測器の差が列挙方法だけで、比較元に
    # 下位階層のPythonがない場合に限り、両方式が記録するパスと行遷移は一致する。
    marker = Path(folder) / POLICY_FILE
    if not marker.is_file():
        return False
    recursive = (
        'path.relative_to(FRONTEND).as_posix(): path.as_posix() for path in FRONTEND.rglob("*.py")'
    )
    flat = 'path.name: path.as_posix() for path in FRONTEND.glob("*.py")'
    fixture = (ROOT / BROWSER_FIXTURE).read_text(encoding="utf-8")
    policy = marker.read_text().strip()
    if policy == coverage_policy(legacy_comments=True):
        return True
    if policy in {
        coverage_policy(previous_agent_root=root) for root in ("agent", "packages/agent/src/agent")
    }:
        return True
    # 比較元に存在しない新パッケージは、そのコミットで計測できる行を増やさない。
    tree = subprocess.run(["git", "ls-tree", "-drz", "--name-only", sha], cwd=ROOT, capture_output=True)
    if tree.returncode == 0:
        directories = set(os.fsdecode(tree.stdout).split("\0"))
        if policy == coverage_policy(directories=directories):
            return True
    if fixture.count(recursive) != 1 or policy != coverage_policy(fixture.replace(recursive, flat)):
        return False
    root = "packages/frontend/src/web_app/"
    paths = subprocess.check_output(
        ["git", "ls-tree", "-r", "-z", "--name-only", sha, "--", root], cwd=ROOT
    ).split(b"\0")
    files = [path.removeprefix(root.encode()) for path in paths if path.endswith(b".py")]
    return bool(files) and all(b"/" not in path for path in files)


def merged_pr_coverage(repository, branch, sha):
    with TemporaryDirectory() as folder:
        if download_merged_coverage(repository, branch, sha, folder) and compatible_baseline(
            folder, sha
        ):
            return line_coverage(Path(folder) / "coverage.xml")
    return None


def only_browser_timeouts(junit):
    report = ElementTree.parse(junit)
    failures = list(report.iter("failure"))
    return (
        bool(failures)
        and report.find(".//error") is None
        and all("playwright._impl._errors.TimeoutError" in (entry.text or "") for entry in failures)
    )


def frontend_builder(checkout):
    """比較元のディレクトリ構成から画面配布物のビルダーを選ぶ。"""
    return next(
        candidate
        for candidate in (
            "packages/tools/packaging/build_frontend.py",
            "tools/packaging/build_frontend.py",
            "tools/build_frontend.py",
        )
        if (checkout / candidate).is_file()
    )


def measure_base_coverage(sha):
    print(f"No coverage artifact matches {sha}; measuring the base in this PR run.", flush=True)
    env = os.environ.copy()
    for name in ("GH_TOKEN", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"):
        env.pop(name, None)

    with TemporaryDirectory() as folder:
        path = Path(folder) / "base"
        subprocess.run(["git", "worktree", "add", "--detach", str(path), sha], check=True, env=env)
        try:
            subprocess.run(["task", "setup", "browser:install"], cwd=path, check=True, env=env)
            builder = frontend_builder(path)
            subprocess.run(
                ["uv", "run", "--locked", "--all-packages", "python", builder],
                cwd=path,
                check=True,
                env=env,
            )
            (path / "artifacts").mkdir(exist_ok=True)
            # 同じ計測方法で比較するため、ベースの実装とテストに現在のブラウザー計測だけを加える。
            fixture = path / BROWSER_FIXTURE
            instrumentation = (ROOT / BROWSER_FIXTURE).read_text(encoding="utf-8")
            if not fixture.is_file() or instrumentation not in fixture.read_text(encoding="utf-8"):
                with fixture.open("a", encoding="utf-8") as stream:
                    stream.write("\n" + instrumentation)
            (path / BROWSER_TRACE).write_bytes((ROOT / BROWSER_TRACE).read_bytes())
            report = Path("artifacts/coverage.xml")
            config = ROOT / "pyproject.toml"
            with config.open("rb") as file:
                roots = tomllib.load(file)["tool"]["coverage"]["run"]["source"]
            for previous in ("agent", "packages/agent/src/agent"):
                if (path / previous / "jobs.py").is_file():
                    roots.remove("packages/model/src")
                    roots[roots.index("packages/agent/src")] = previous
                    break
            if not (path / "packages/tools").exists() and (path / "tools").is_dir():
                roots = ["tools" if root == "packages/tools" else root for root in roots]
            with (path / "pyproject.toml").open("rb") as file:
                suites = tomllib.load(file)["tool"]["pytest"]["ini_options"]["testpaths"]
            architecture = "tests/architecture/frontend"
            if "tests/architecture" in suites and (path / architecture / "package-lock.json").is_file():
                subprocess.run(
                    ["npm", "ci", "--prefix", architecture, "--ignore-scripts", "--no-audit"],
                    cwd=path,
                    env=env,
                    check=True,
                )
            uv = ["uv", "run", "--locked", "--all-packages"]
            parts = path / "artifacts/baseline-coverage"
            parts.mkdir()
            for index, suite in enumerate(suites):
                # 通常のCIと同じ単位で収集し、同名テストと各スイートの補助モジュールを分離する。
                junit = parts / f"suite-{index}.xml"
                suite_env = {**env, "COVERAGE_FILE": str(parts / f".coverage.{index}")}
                command = [
                    *uv,
                    "pytest",
                    "-q",
                    suite,
                    *(f"--cov={root}" for root in roots if (path / root).is_dir()),
                    f"--cov-config={config}",
                    "--cov-report=",
                    f"--junitxml={junit}",
                ]
                result = subprocess.run(command, cwd=path, env=suite_env)
                if result.returncode == 1 and junit.is_file() and only_browser_timeouts(junit):
                    print(f"Retrying {suite} after a Playwright timeout", flush=True)
                    result = subprocess.run(command, cwd=path, env=suite_env)
                result.check_returncode()
            subprocess.run([*uv, "coverage", "combine", str(parts)], cwd=path, env=env, check=True)
            subprocess.run([*uv, "coverage", "xml", "-o", str(report)], cwd=path, env=env, check=True)
            return line_coverage(path / report)
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(path)], check=True, env=env)


def baseline_coverage(repository, branch, sha):
    coverage = merged_pr_coverage(repository, branch, sha)
    return measure_base_coverage(sha) if coverage is None else coverage


def branch_rules(repository, branch):
    branch_ref = quote(branch, safe="")
    return github_json(f"repos/{repository}/rules/branches/{branch_ref}")


def coverage_limits(rules):
    thresholds = [rule["parameters"] for rule in rules if rule["type"] == "code_coverage"]
    if not thresholds:
        raise ValueError("ブランチに code_coverage ルールがありません")
    minimum = max((rule.get("minimum_coverage", 0) for rule in thresholds), default=0)
    max_drop = min(
        (drop for rule in thresholds if (drop := rule.get("max_coverage_drop", 0)) > 0),
        default=0,
    )
    if not minimum and not max_drop:
        raise ValueError("code_coverage に有効な下限または低下幅が必要です")
    return minimum, max_drop


def main(report_path):
    repository = os.environ["GITHUB_REPOSITORY"]
    branch = os.environ["BASE_BRANCH"]
    minimum, max_drop = coverage_limits(branch_rules(repository, branch))
    current = line_coverage(report_path)
    print(f"PR line coverage: {float(current):.2f}%")
    print(
        f"Active rules: minimum {float(minimum):g}%, "
        f"maximum drop {float(max_drop):g} points (0 = disabled)"
    )
    if current < minimum:
        raise ValueError("PR line coverage is below the configured minimum")

    if max_drop:
        baseline = baseline_coverage(repository, branch, os.environ["BASE_SHA"])
        drop = baseline - current
        print(f"{branch} line coverage: {float(baseline):.2f}%; drop: {float(drop):+.2f} points")
        if drop > max_drop:
            raise ValueError("PR line coverage drop exceeds the configured maximum")


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except (
        OSError,
        ValueError,
        KeyError,
        ElementTree.ParseError,
        subprocess.CalledProcessError,
    ) as error:
        sys.exit(f"Line coverage check failed: {error}")
