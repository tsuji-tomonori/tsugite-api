"""選択したpytestスイートの実行結果と、リポジトリ相対パスのカバレッジを保存する。"""

import json
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

ARTIFACTS = Path("artifacts")
PARTS = ARTIFACTS / "coverage-parts"


def part_name(suite):
    return suite.replace("/", "-") + ".sqlite"


def run_parts(suites, *, pytest_args: Sequence[str] = ()):
    from coverage import CoverageData

    PARTS.mkdir(parents=True, exist_ok=True)
    failed_suites = []
    for suite in suites:
        if (
            suite == "tests/architecture"
            and Path("tests/architecture/frontend/package-lock.json").is_file()
        ):
            subprocess.run(
                [
                    "npm",
                    "ci",
                    "--prefix",
                    "tests/architecture/frontend",
                    "--ignore-scripts",
                    "--no-audit",
                ],
                check=True,
            )
        part = PARTS / part_name(suite)
        prefix = ARTIFACTS / part.stem
        junit = prefix.with_suffix(".xml")
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            suite,
            "--cov",
            "--cov-config=pyproject.toml",
            f"--junitxml={junit}",
            f"--given-md={prefix}.md",
            f"--given-html={prefix}.html",
            *pytest_args,
        ]
        result = subprocess.run(command, env={**os.environ, "COVERAGE_FILE": str(part.resolve())})
        if result.returncode:
            failed_suites.append(suite)
            continue
        data = CoverageData(basename=str(part))
        data.read()
        executed = sorted(Path(name).as_posix() for name in data.measured_files() if data.lines(name))
        part.with_suffix(".json").write_text(json.dumps(executed) + "\n")
        if not executed:
            part.write_bytes(b"")
    if failed_suites:
        sys.exit("テストに失敗した対象　" + "、".join(failed_suites))


if __name__ == "__main__":
    run_parts(sys.argv[1:])
