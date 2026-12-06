"""CDKとLambdaに配布する依存パッケージの監査結果を保存する。"""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from aws_cdk import App, Aspects
from cdk_nag import AwsSolutionsChecks

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def synthesize_report(target: Path) -> Path:
    from packages.infra.src.stack import CatalogStack

    app = App(outdir=str(target))
    CatalogStack(app, "TsugiteApi")
    Aspects.of(app).add(AwsSolutionsChecks(verbose=True))
    app.synth()
    return next(target.glob("*NagReport.csv"))


def audit_layers(build: Path, out: Path) -> None:
    from packages.tools.packaging.build_backend import LAMBDA_LAYERS

    failures = []
    for name, _, _ in LAMBDA_LAYERS:
        with ZipFile(build / f"{name}-layer.zip") as layer, TemporaryDirectory() as directory:
            metadata = [
                path
                for path in layer.namelist()
                if path.startswith("python/")
                and path.count("/") == 2
                and path.endswith(".dist-info/METADATA")
            ]
            if not metadata:
                raise ValueError(f"{name} のレイヤーに依存パッケージのメタデータがありません")
            layer.extractall(directory, metadata)
            filename = "dependency-audit.json" if name == "runtime" else f"dependency-audit-{name}.json"
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pip_audit",
                    "--strict",
                    "--path",
                    str(Path(directory) / "python"),
                    "--format",
                    "json",
                    "--output",
                    str(out / filename),
                ]
            )
            if result.returncode:
                failures.append(name)
                report = out / filename
                if report.is_file():
                    data = json.loads(report.read_text(encoding="utf-8"))
                    for dependency in data["dependencies"]:
                        for vulnerability in dependency.get("vulns", []):
                            print(
                                f"{name}: {dependency['name']}=={dependency['version']} "
                                f"{vulnerability['id']} 修正版: {', '.join(vulnerability['fix_versions'])}"
                            )
    if failures:
        raise SystemExit("依存パッケージの監査に失敗したレイヤー　" + "、".join(failures))


def main():
    report = synthesize_report(ROOT / "build/security-synth")
    out = ROOT / "artifacts"
    out.mkdir(exist_ok=True)
    shutil.copyfile(report, out / "cdk-nag.csv")
    audit_layers(ROOT / "build", out)


if __name__ == "__main__":
    main()
