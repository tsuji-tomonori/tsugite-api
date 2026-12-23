"""差分からCIの検査対象を選び、変更したテスト群と検証済みの分岐点のカバレッジを集計する。"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from xml.etree import ElementTree

from packages.tools.ci.check_coverage import (
    POLICY_FILE,
    compatible_coverage,
    coverage_policy,
    download_merged_coverage,
    frontend_builder,
)
from packages.tools.ci.ci_coverage_parts import ARTIFACTS, PARTS, part_name, run_parts

#: ブラウザーE2E
BROWSER = "tests/e2e/browser"
#: 開発ツール
TOOLS = "packages/tools/tests"
#: アーキテクチャ
ARCHITECTURE = "tests/architecture"
AGENT = "packages/agent/tests"
MODEL = "packages/model/tests"
#: API呼び出し認証
API_AUTH = "packages/api-auth/tests"
#: バックエンド
BACKEND = "packages/backend/tests"
#: データベース
DATABASE = "packages/database/tests"
#: フロントエンド
FRONTEND = "packages/frontend/tests"
#: サンプルAPI
SAMPLE_API = "packages/sample_api/tests"
#: インフラ
INFRA = "packages/infra/tests"
FULL = {"full"}


def affected(path, suites):
    if path == "tests/architecture/frontend/test_scene_coverage.py":
        return {ARCHITECTURE, BROWSER}
    if path in {"tests/e2e/browser/conftest.py", "tests/support/pyodide_trace.py"}:
        return FULL
    for suite in suites:
        if path.startswith(suite + "/"):
            return {suite, "types"} if suite in {AGENT, MODEL, FRONTEND} else {suite}
    if path.startswith("docs/requirements/items/"):
        item = Path(path)
        if item.suffix != ".md" or not item.is_file():
            return FULL
        from packages.tools.testing.requirement_evidence import AWS, PREFIX

        targets = set()
        for line in item.read_text(encoding="utf-8").splitlines():
            if line.startswith(PREFIX):
                source = line.removeprefix(PREFIX).lstrip("`").partition("::")[0]
                suite = next((suite for suite in [*suites, AWS] if source.startswith(suite + "/")), "")
                if not suite:
                    return FULL
                targets.add("aws" if suite == AWS else suite)
        return targets or FULL
    if path == "packages/tools/testing/mutation_test.py" or path.startswith(
        "packages/tools/testing/mutations/"
    ):
        return {TOOLS}
    if (
        path.startswith(("packages/sample_api/", "docs/generated/sample-api/"))
        or path == "packages/tools/design/sample_openapi.py"
    ):
        return {SAMPLE_API, INFRA, BACKEND, BROWSER, TOOLS, "design", "audit", "aws"}
    if path in {
        "docs/generated/log-events.md",
        "packages/tools/design/log_inventory.py",
        "packages/tools/design/effects.py",
        "packages/tools/design/generate.py",
    }:
        return {TOOLS, "design", "infra_design"}
    if path.startswith("docs/generated/infra/") or path in {
        "packages/tools/design/infrastructure.py",
        "packages/tools/design/infra_schema.py",
        "packages/tools/design/aws_quotas.py",
        "packages/tools/design/quota_catalog.py",
        "packages/tools/design/infra_translate.py",
        "packages/tools/design/architecture_overview.py",
    }:
        return {TOOLS, "infra_design"}
    if path.startswith("docs/generated/"):
        return {"design", TOOLS}
    if path.lower().endswith(".md") and (
        "/" not in path
        or path.startswith(("docs/", "deploy/", ".agents/", ".github/"))
        or Path(path).name.lower() == "readme.md"
    ):
        return set()
    if path.startswith("packages/logging/"):
        return {
            "packages/logging/tests",
            SAMPLE_API,
            "design",
            API_AUTH,
            AGENT,
            MODEL,
            BACKEND,
            FRONTEND,
            BROWSER,
            TOOLS,
            INFRA,
            "types",
            "aws",
            "aws_portal",
        }
    if path.startswith("packages/api-auth/"):
        return {API_AUTH, BACKEND, INFRA, TOOLS, "types", "aws", "audit"}
    if path.startswith("packages/backend/"):
        return {API_AUTH, AGENT, BACKEND, BROWSER, TOOLS, "types", "design", "aws"}
    if path.startswith("packages/database/"):
        return {API_AUTH, DATABASE, AGENT, BACKEND, BROWSER, TOOLS, "types", "design", "aws"}
    if path.endswith(
        (
            "/web_app/content/guide_content.py",
            "/web_app/content/guide_features.py",
            "/web_app/content/guide_search.py",
            "/web_app/content/portal_labels.py",
        )
    ):
        return {AGENT, FRONTEND, BROWSER, BACKEND, TOOLS, "types"}
    if path == "packages/tools/packaging/build_frontend.py":
        return {FRONTEND, BROWSER, TOOLS, "aws_portal"}
    if path == "packages/frontend/src/web_app/routing/workspace_path.py":
        return {FRONTEND, BROWSER, TOOLS, "design", "types", "aws_portal"}
    if path.startswith("packages/frontend/typings/"):
        return {FRONTEND, "types"}
    if path.startswith("packages/frontend/src/web_app/") and path.endswith(".py"):
        return {FRONTEND, BROWSER, "types", "aws_portal"}
    if path == "packages/frontend/public/index.html":
        return {FRONTEND, BROWSER, "aws_portal"}
    if path == "packages/frontend/pyproject.toml":
        return {FRONTEND, BROWSER, TOOLS, "aws_portal", "types"}
    if path.startswith("packages/frontend/"):
        return {FRONTEND, BROWSER}
    if path == "packages/agent/pyproject.toml":
        return {API_AUTH, AGENT, BACKEND, BROWSER, INFRA, TOOLS, "types", "audit", "aws"}
    if path.startswith("packages/agent/"):
        return {AGENT, BACKEND, BROWSER, INFRA, "types", "audit", "aws"}
    if path.startswith("packages/model/"):
        return {MODEL, INFRA, "types", "audit", "aws"}
    if path == "packages/tools/packaging/build_chat.py":
        return {MODEL, INFRA, TOOLS, "types", "audit", "aws"}
    if path == "deploy/config/alerts.toml":
        return {INFRA, "types", "aws", "audit"}
    if path.startswith("packages/infra/"):
        return (
            {INFRA, TOOLS, "aws", "audit"}
            if path.endswith(
                (
                    "/pyproject.toml",
                    "/stack.py",
                    "/components/delivery.py",
                    "/components/storage.py",
                    "/components/functions.py",
                    "/components/scope_compatibility.py",
                )
            )
            else {INFRA, "aws", "audit"}
        )
    if path == "packages/tools/testing/compare_decision_types.py":
        return {TOOLS, "types"}
    if path.startswith("packages/tools/design/"):
        return {TOOLS, "design"}
    if path == "packages/tools/pyproject.toml":
        return {TOOLS}
    if path == "tests/e2e/pyproject.toml":
        return {BROWSER, "aws"}
    if path in {
        "packages/tools/testing/emulator_e2e.py",
        "packages/tools/packaging/build_backend.py",
    } or path.startswith("tests/e2e/aws/"):
        return {"aws", "audit"} if path == "packages/tools/packaging/build_backend.py" else {"aws"}
    if path == "packages/tools/ci/audit_infra.py":
        return {"audit"}
    if path == "packages/tools/testing/test_report.py":
        return {BROWSER, "aws"}
    if path.startswith("docs/examples/") or path == "packages/tools/demo/seed_marketplace.py":
        return {BACKEND, BROWSER, INFRA, "aws"}
    if path == "packages/tools/testing/create_git_hook_fixture.sh":
        return {"hooks", TOOLS}
    if path.startswith(".githooks/") or path in {
        ".gitmessage.txt",
        "packages/tools/testing/test_git_hooks.sh",
    }:
        return {"hooks"}
    return FULL


def changed_paths(base):
    output = subprocess.check_output(
        ["git", "diff", "--no-renames", "--name-only", "-z", base, "HEAD", "--"]
    )
    return [os.fsdecode(name) for name in output.split(b"\0") if name]


def lock_projects(previous, current):
    """ロックの変更を消費するワークスペースを旧版と新版の両方から求める。"""
    if {k: v for k, v in previous.items() if k != "package"} != {
        k: v for k, v in current.items() if k != "package"
    }:
        return {"uv.lock"}
    versions = []
    owners: dict[str, set[str]] = {}
    for lock in (previous, current):
        entries: dict[str, list[dict[str, Any]]] = {}
        graph: dict[str, set[str]] = {}
        members = {}
        for package in lock["package"]:
            name = package["name"]
            entries.setdefault(name, []).append(package)
            edges = graph.setdefault(name, set())
            edges.update(dep["name"] for dep in package.get("dependencies", []))
            for key in ("optional-dependencies", "dev-dependencies"):
                for group in package.get(key, {}).values():
                    edges.update(dep["name"] for dep in group)
            source = package["source"]
            member = source.get("editable", source.get("virtual"))
            if member is not None:
                members[name] = (Path(member) / "pyproject.toml").as_posix()
        versions.append(entries)
        for member, path in members.items():
            pending = [member]
            seen = set()
            while pending:
                name = pending.pop()
                if name in seen or (name != member and name in members):
                    continue
                seen.add(name)
                owners.setdefault(name, set()).add(path)
                pending.extend(graph.get(name, ()))
    old, new = versions
    affected_projects = set()
    for name in old.keys() | new.keys():
        if old.get(name) != new.get(name):
            affected_projects.update(owners.get(name, {"uv.lock"}))
    return affected_projects or {"uv.lock"}


def select(paths, suites, cached, *, acceptance=()):
    flags = set().union(*(affected(path, suites) for path in paths))
    flags.update(acceptance)
    with Path(__file__).resolve().parents[3].joinpath("pyproject.toml").open("rb") as file:
        roots = tomllib.load(file)["tool"]["coverage"]["run"]["source"]
    measured_changes = {
        path
        for path in paths
        if path.endswith(".py")
        and "/tests/" not in path
        and any(path.startswith(root + "/") for root in roots)
    }
    if {"packages/backend/pyproject.toml", "packages/database/pyproject.toml"}.intersection(paths):
        flags.add("audit")
    if any(
        p.startswith(("packages/infra/", "packages/tools/", "packages/sample_api/"))
        and p.endswith(".py")
        for p in paths
    ):
        flags.add("types")
    full = "full" in flags
    if full:
        flags.update({"types", "design", "aws", "audit", "hooks"})
    selected = set(suites) if full else flags.intersection(suites)
    if ARCHITECTURE in suites and (full or selected or any(p.endswith((".py", ".pyi")) for p in paths)):
        selected.add(ARCHITECTURE)
    # The legacy artifact has a complete XML report but no per-suite data.
    reuse_xml = not selected and not full and (cached / "coverage.xml").is_file()
    if selected and not full:
        for suite in suites:
            part = cached / "coverage-parts" / part_name(suite)
            index = part.with_suffix(".json")
            if (
                measured_changes
                and part.is_file()
                and part.stat().st_size
                and (not index.is_file() or measured_changes.intersection(json.loads(index.read_text())))
            ):
                selected.add(suite)
    aws = "aws" in flags or "aws_portal" in flags
    synth = aws or "audit" in flags or "infra_design" in flags
    return {
        "full": full,
        "suites": [suite for suite in suites if suite in selected],
        #: Ruff（書式・静的解析）
        "lint": full or any(path.endswith((".py", ".pyi")) for path in paths),
        #: 型検査
        "types": "types" in flags,
        #: API設計書・契約の生成
        "design": "design" in flags,
        #: 依存関係・CDK監査
        "audit": "audit" in flags,
        "hooks": "hooks" in flags and Path("packages/tools/testing/test_git_hooks.sh").exists(),
        #: CDK合成・インフラ文書生成
        "synth": synth,
        "frontend_build": bool(selected & {BROWSER, BACKEND, TOOLS}) and not synth,
        "chromium": BROWSER in selected or aws,
        #: AWSエミュレーターE2E
        "aws": aws,
        "aws_portal_only": "aws_portal" in flags and "aws" not in flags,
        "report": BROWSER in selected and aws,
        "reuse_xml": reuse_xml,
    }


def parallel_packages():
    """パッケージ側で宣言した分野を、並列テストと完了の定義で共有する。"""
    root = Path(__file__).resolve().parents[3]
    labels = {}
    for project in sorted((root / "packages").glob("*/pyproject.toml")):
        with project.open("rb") as file:
            verify = tomllib.load(file).get("tool", {}).get("tsugite", {}).get("verify")
        if verify is not None:
            labels[(project.parent.relative_to(root) / "tests").as_posix()] = verify["label"]
    return labels


def configured_suites():
    with Path("pyproject.toml").open("rb") as file:
        return tomllib.load(file)["tool"]["pytest"]["ini_options"]["testpaths"]


def main_suites():
    """同じツリーの成功した計測を引き継ぎ、欠けたスイートだけをmainで再計測する。"""
    suites = configured_suites()
    reused = []
    if os.environ["GITHUB_EVENT_NAME"] == "push":
        with TemporaryDirectory() as directory:
            cache = Path(directory)
            found = download_merged_coverage(
                os.environ["GITHUB_REPOSITORY"],
                os.environ["GITHUB_REF_NAME"],
                os.environ["GITHUB_SHA"],
                cache,
            )
            if found and compatible_coverage(cache):
                PARTS.mkdir(parents=True, exist_ok=True)
                for suite in suites:
                    part = cache / "coverage-parts" / part_name(suite)
                    index = part.with_suffix(".json")
                    if part.is_file() and index.is_file():
                        for file in (part, index):
                            shutil.copyfile(file, PARTS / file.name)
                        reused.append(suite)
    remaining = [suite for suite in suites if suite not in reused]
    print(f"比較元から引き継ぐスイート: {reused}\n再計測するスイート: {remaining}")
    write_outputs(
        {
            "suites": [suite for suite in remaining if suite != BROWSER],
            "browser": BROWSER in remaining,
            "reused": bool(reused),
        }
    )


def validate_main_plan():
    """失敗・欠落・選択の不一致を集約前に拒否する。"""
    if os.environ["MAIN_PLAN_RESULT"] != "success":
        raise ValueError("mainの測定計画が成功していません")
    suites = json.loads(os.environ["MAIN_SUITES"])
    browser = json.loads(os.environ["MAIN_BROWSER"])
    reused = json.loads(os.environ["MAIN_REUSED"])
    configured = configured_suites()
    if (
        not isinstance(suites, list)
        or any(
            not isinstance(suite, str) or suite not in configured or suite == BROWSER for suite in suites
        )
        or len(suites) != len(set(suites))
        or not isinstance(browser, bool)
        or not isinstance(reused, bool)
    ):
        raise ValueError("mainの測定計画の形式が不正です")
    selected = {*suites, BROWSER} if browser else set(suites)
    remaining = set(configured) - selected
    if reused != bool(remaining) or (reused and os.environ["GITHUB_EVENT_NAME"] != "push"):
        raise ValueError("mainの測定計画と再利用条件が一致しません")
    for name, enabled in (("MAIN_MEASURE_RESULT", bool(suites)), ("MAIN_BROWSER_RESULT", browser)):
        if os.environ[name] != ("success" if enabled else "skipped"):
            raise ValueError(f"mainの測定計画とジョブ結果が一致しません：{name}")


def scope_inputs(base):
    merge_base = subprocess.check_output(["git", "merge-base", base, "HEAD"], text=True).strip()
    paths = changed_paths(merge_base)
    if "uv.lock" in paths and Path("uv.lock").is_file():
        old = subprocess.run(["git", "show", f"{merge_base}:uv.lock"], capture_output=True)
        if old.returncode == 0:
            with Path("uv.lock").open("rb") as stream:
                projects = lock_projects(tomllib.loads(old.stdout.decode()), tomllib.load(stream))
            paths = [path for path in paths if path != "uv.lock"] + sorted(projects)
    suites = configured_suites()
    cached = Path(os.environ["RUNNER_TEMP"]) / "tsugite-base-coverage"
    return merge_base, paths, suites, cached


def write_outputs(values):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        for key, value in values.items():
            print(f"{key}={value if isinstance(value, str) else json.dumps(value)}", file=output)


def missing_parts(result, suites, cached):
    if not result["suites"]:
        return []
    return [
        suite
        for suite in suites
        if suite not in result["suites"] and not (cached / "coverage-parts" / part_name(suite)).is_file()
    ]


def acceptance_plan(paths, suites, cached):
    """差分検査に全要件の受入層を加え、同じ先端で証跡を取得する。"""
    from packages.tools.testing.requirement_evidence import AWS, catalog

    items, errors = catalog(Path.cwd(), [*suites, AWS])
    if errors:
        raise ValueError("\n".join(errors))
    required = {
        "aws" if check.suite == AWS else check.suite for checks in items.values() for check in checks
    }
    return select(paths, suites, cached, acceptance=required)


def inspect_base(base):
    merge_base, paths, suites, cached = scope_inputs(base)
    if not any("full" in affected(path, suites) for path in paths):
        cached.mkdir(exist_ok=True)
        download_merged_coverage(
            os.environ["GITHUB_REPOSITORY"], os.environ["BASE_BRANCH"], merge_base, cached
        )
    cached = coverage_cache(cached)
    result = acceptance_plan(paths, suites, cached)
    write_outputs({"missing": missing_parts(result, suites, cached)})


def coverage_cache(cached):
    return cached if compatible_coverage(cached) else cached / "no-compatible-baseline"


def measure_missing_base_parts(base, missing):
    # PRで実行するスイートと、全体カバレッジの合算にだけ必要な比較元の計測を分ける。
    merge_base, _, _, cached = scope_inputs(base)
    destination = coverage_cache(cached) / "coverage-parts"
    destination.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    for name in ("VIRTUAL_ENV", "GH_TOKEN", "UV_PROJECT_ENVIRONMENT"):
        env.pop(name, None)
    with TemporaryDirectory() as folder:
        checkout = Path(folder) / "base"
        subprocess.run(["git", "worktree", "add", "--detach", str(checkout), merge_base], check=True)
        try:
            uv = ["uv", "run", "--locked", "--all-packages"]
            if BROWSER in missing:
                subprocess.run(
                    [*uv, "playwright", "install", "--with-deps", "chromium", "--only-shell"],
                    cwd=checkout,
                    env=env,
                    check=True,
                )
            if set(missing) & {BROWSER, BACKEND, TOOLS}:
                builder = frontend_builder(checkout)
                subprocess.run([*uv, "python", builder], cwd=checkout, env=env, check=True)
            subprocess.run(
                [
                    *uv,
                    "python",
                    str(Path(__file__).with_name("ci_coverage_parts.py").resolve()),
                    *missing,
                ],
                cwd=checkout,
                env=env,
                check=True,
            )
            for suite in missing:
                part = checkout / PARTS / part_name(suite)
                for file in (part, part.with_suffix(".json")):
                    shutil.copyfile(file, destination / file.name)
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(checkout)], check=True)


def plan(base):
    merge_base, paths, suites, cached = scope_inputs(base)
    cached = coverage_cache(cached)
    result = acceptance_plan(paths, suites, cached)
    PARTS.mkdir(parents=True, exist_ok=True)
    (ARTIFACTS / POLICY_FILE).write_text(coverage_policy() + "\n")
    for suite in suites:
        source = cached / "coverage-parts" / part_name(suite)
        if suite not in result["suites"] and source.is_file():
            shutil.copyfile(source, PARTS / source.name)
            index = source.with_suffix(".json")
            if index.is_file():
                shutil.copyfile(index, PARTS / index.name)
    if result["reuse_xml"]:
        shutil.copyfile(cached / "coverage.xml", ARTIFACTS / "coverage.xml")
    package_labels = parallel_packages()
    result["packages"] = [
        Path(suite).parent.name for suite in result["suites"] if suite in package_labels
    ]
    result["setup"] = any(value for key, value in result.items() if key != "reuse_xml")
    result["coverage"] = bool(result["suites"]) or result["reuse_xml"]
    result["documents"] = any(path.lower().endswith(".md") for path in paths)
    result["coverage_base"] = merge_base if result["reuse_xml"] else base
    (ARTIFACTS / "ci-plan.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    write_outputs(result)


def write_coverage_report(destination):
    from coverage import Coverage

    # 全スイートの計測済みデータを、同名の app.py も識別できるリポジトリ相対パスで出力する。
    coverage = Coverage(source=[str(Path.cwd())])
    coverage.load()
    coverage.xml_report(outfile=str(destination))
    totals: dict[str, list[int]] = {}
    for entry in ElementTree.parse(destination).iter("class"):
        path = Path(entry.attrib["filename"])
        area = path.parts[1] if path.parts[0] == "packages" else path.parts[0]
        counts = totals.setdefault(area, [0, 0])
        lines = entry.findall("./lines/line")
        counts[0] += sum(int(line.attrib["hits"]) > 0 for line in lines)
        counts[1] += len(lines)
    for area, (covered, total) in sorted(totals.items()):
        if total:
            print(f"{area}: {covered}/{total} lines ({100 * covered / total:.2f}%)")


def run_suites():
    plan_data = json.loads((ARTIFACTS / "ci-plan.json").read_text())
    suites = plan_data["suites"]
    parallel = {f"packages/{package}/tests" for package in plan_data["packages"]}
    if BROWSER in suites and "BROWSER_JOB_RESULT" in os.environ:
        if os.environ["BROWSER_JOB_RESULT"] != "success":
            raise ValueError("選択されたブラウザーE2Eが完了していません")
        parallel.add(BROWSER)
    try:
        run_parts([suite for suite in suites if suite not in parallel])
    finally:
        reports = ElementTree.Element("testsuites")
        for suite in suites:
            junit = (ARTIFACTS / part_name(suite)).with_suffix(".xml")
            if junit.is_file():
                reports.extend(ElementTree.parse(junit).iter("testsuite"))
        ElementTree.ElementTree(reports).write(ARTIFACTS / "junit.xml", encoding="utf-8")
    combine_coverage()


def combine_coverage():
    parts = [PARTS / part_name(suite) for suite in configured_suites()]
    measured = [str(part) for part in parts if part.stat().st_size]
    subprocess.run([sys.executable, "-m", "coverage", "combine", "--keep", *measured], check=True)
    write_coverage_report(ARTIFACTS / "coverage.xml")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument("--base")
    command.add_argument("--inspect-base")
    command.add_argument("--measure-base")
    command.add_argument("--combine-main", action="store_true")
    command.add_argument("--main-suites", action="store_true")
    command.add_argument("--validate-main-plan", action="store_true")
    command.add_argument("--run-suites", action="store_true")
    args = parser.parse_args()
    if args.base:
        plan(args.base)
    elif args.main_suites:
        main_suites()
    elif args.validate_main_plan:
        validate_main_plan()
    elif args.combine_main:
        combine_coverage()
        (ARTIFACTS / POLICY_FILE).write_text(coverage_policy() + "\n")
    elif args.inspect_base:
        inspect_base(args.inspect_base)
    elif args.measure_base:
        measure_missing_base_parts(args.measure_base, json.loads(os.environ["MISSING_SUITES"]))
    else:
        run_suites()
