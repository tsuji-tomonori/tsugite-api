"""同名のGitHub成果物から、元のPRと検証先端を照合できる証跡を選ぶ。"""

import argparse
import subprocess
import sys
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from packages.tools.ci.check_coverage import github_json

EVIDENCE = "requirement-evidence"
DOWNLOAD_ERROR = (ValueError, subprocess.CalledProcessError)
INVALID_EVIDENCE = (KeyError, UnicodeError, ElementTree.ParseError)


def source_matches(bundle: ZipFile, name: str, pr: int, head: str, allow_missing_pr: bool) -> bool:
    """失敗時の中間成果物や、別PR・別先端の記録を除外する。"""
    try:
        try:
            if bundle.read("source-pr").decode("utf-8").strip() != str(pr):
                return False
        except KeyError:
            if not allow_missing_pr:
                return False
        if name == EVIDENCE:
            header = f"対象コミット　`{head}`"
            if header not in bundle.read("report.md").decode("utf-8").splitlines():
                return False
            report = ElementTree.fromstring(bundle.read("requirements.xml"))
            if report.tag != "testsuite" or any(
                report.get(key, "0") != "0" for key in ("failures", "errors")
            ):
                return False
            if any(node.tag in {"failure", "error"} for node in report.iter()):
                return False
        return True
    except INVALID_EVIDENCE:
        return False


def download(
    repo: str,
    run: int,
    name: str,
    pr: int,
    head: str,
    output: Path | None = None,
    *,
    matched: bool = False,
) -> int:
    """成功した実行に限定した呼び出しから、その証跡IDを特定して必要な場合だけ展開する。"""
    if output is not None and output.exists() and any(output.iterdir()):
        raise ValueError("証跡の展開先には空のディレクトリを指定してください")
    endpoint = f"repos/{repo}/actions/runs/{run}/artifacts"
    pages = github_json(endpoint, "-f", f"name={name}", "-f", "per_page=100", "--paginate", "--slurp")
    ordered = sorted(
        (
            item
            for page in pages
            for item in page["artifacts"]
            if item["name"] == name and not item["expired"]
        ),
        key=lambda item: (item["created_at"], item["id"]),
        reverse=True,
    )
    with TemporaryDirectory() as folder:
        candidate = Path(folder) / "artifact.zip"
        for item in ordered:
            artifact = item["id"]
            with candidate.open("wb") as stream:
                result = subprocess.run(
                    ["gh", "api", f"repos/{repo}/actions/artifacts/{artifact}/zip"],
                    stdout=stream,
                    check=False,
                )
            if result.returncode:
                continue
            try:
                with ZipFile(candidate) as bundle:
                    if not source_matches(bundle, name, pr, head, matched and len(ordered) == 1):
                        continue
                    if output is not None:
                        if any(
                            Path(s).is_absolute() or ".." in Path(s).parts or "\\" in s
                            for s in bundle.namelist()
                        ):
                            continue
                        extracted = Path(folder) / f"artifact-{artifact}"
                        bundle.extractall(extracted)
                        copytree(extracted, output, dirs_exist_ok=True)
                    return artifact
            except BadZipFile:
                continue
    raise ValueError(f"実行 {run} に PR #{pr} ({head}) の {name} がありません")


def main() -> int:
    """配備と証跡公開から同じ成果物の照合を呼び出す。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo")
    parser.add_argument("run", type=int)
    parser.add_argument("name", choices=(EVIDENCE, "requirements"))
    parser.add_argument("pr", type=int)
    parser.add_argument("head")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--matched", action="store_true")
    args = parser.parse_args()
    try:
        download(args.repo, args.run, args.name, args.pr, args.head, args.output, matched=args.matched)
    except DOWNLOAD_ERROR as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
