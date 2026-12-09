"""固定したLinux用の依存パッケージから、Dockerを使わずにバックエンドのLambda配布物を作る。"""

import ast
import csv
import io
import os
import shutil
import subprocess
import sys
import tomllib
from importlib.util import resolve_name
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[3]
LAMBDA_LAYERS = (
    ("runtime", "3.15", ["--package", "tsugite-api-auth", "--no-dev"]),
    ("sample-api", "3.15", ["--package", "tsugite-sample-api", "--no-dev"]),
    ("decision-model", "3.14", ["--project", "packages/model/decision-model", "--no-dev"]),
    ("model-sdk", "3.15", ["--package", "tsugite-model", "--no-dev"]),
)


def sync_layer(requirements, archive, python_version="3.15"):
    """Sync hash-locked Lambda wheels and publish a reproducible python/ archive."""
    with TemporaryDirectory(dir=archive.parent) as directory:
        stage = Path(directory)
        target = stage / "python"
        subprocess.run(
            [
                "uv",
                "pip",
                "sync",
                "--no-config",
                "--no-cache",
                "--no-installer-metadata",
                "--link-mode",
                "copy",
                "--only-binary",
                ":all:",
                "--require-hashes",
                "--python-platform",
                "x86_64-manylinux_2_34",
                "--python-version",
                python_version,
                "--target",
                str(target.resolve()),
                str(requirements.resolve()),
            ],
            cwd=requirements.parent,
            env={**os.environ, "UV_COMPILE_BYTECODE": "0"},
            check=True,
        )
        output = stage / archive.name
        with ZipFile(output, "w") as layer:
            files = {
                path.relative_to(target).as_posix(): path
                for path in target.rglob("*")
                if path.is_file()
                and path.relative_to(target).parts[0]
                not in {"bin", "Scripts", ".lock", ".gitignore", "CACHEDIR.TAG"}
                and "__pycache__" not in path.relative_to(target).parts
                and path.suffix not in {".pyc", ".pyo"}
            }
            for name, path in sorted(files.items()):
                data = path.read_bytes()
                if path.name == "RECORD" and path.parent.suffix == ".dist-info":
                    # Generated console scripts have host-specific paths and hashes.
                    rows = csv.reader(io.StringIO(data.decode("utf-8")))
                    normalized = io.StringIO()
                    csv.writer(normalized, lineterminator="\n").writerows(
                        sorted(row for row in rows if row[0] in files)
                    )
                    data = normalized.getvalue().encode("utf-8")
                entry = ZipInfo("python/" + name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100755 << 16
                layer.writestr(entry, data, compress_type=ZIP_DEFLATED)
        os.replace(output, archive)


def build_logging_layer(build_dir):
    """uv が生成した純 Python の wheel を共通ログの Layer に格納する。"""
    with TemporaryDirectory(dir=build_dir) as directory:
        stage = Path(directory)
        subprocess.run(
            ["uv", "build", "--package", "tsugite-logging", "--wheel", "--out-dir", str(stage)],
            cwd=ROOT,
            check=True,
        )
        (wheel,) = stage.glob("*-py3-none-any.whl")
        output = stage / "logging-layer.zip"
        with ZipFile(wheel) as package, ZipFile(output, "w") as layer:
            for name in sorted(package.namelist()):
                if not name.endswith("/"):
                    entry = ZipInfo("python/" + name)
                    entry.create_system = 3
                    entry.external_attr = 0o100644 << 16
                    layer.writestr(entry, package.read(name), ZIP_DEFLATED)
        output.replace(build_dir / output.name)


def build_layers():
    """Export each Lambda's runtime dependencies directly from its lockfile."""
    build_dir = ROOT / "build"
    build_dir.mkdir(exist_ok=True)
    for name, python_version, selection in LAMBDA_LAYERS:
        requirements = build_dir / f"{name}.txt"
        subprocess.run(
            [
                "uv",
                "export",
                "--locked",
                *selection,
                "--no-emit-workspace",
                "--no-emit-package",
                "tsugite-logging",
                "--no-header",
                "-o",
                str(requirements),
            ],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            check=True,
        )
        sync_layer(requirements, build_dir / f"{name}-layer.zip", python_version)


def imports(path, relative):
    package = ".".join(relative.parent.parts)
    for node in ast.walk(ast.parse(path.read_bytes())):
        if isinstance(node, ast.Import):
            yield from (item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = resolve_name("." * node.level + (node.module or ""), package)
            yield module
            yield from (f"{module}.{item.name}" for item in node.names)


def bundle(source, target, handler, extras=()):
    pending = [Path(handler), *extras]
    copied = set()
    if target.exists():
        shutil.rmtree(target)
    while pending:
        relative = pending.pop()
        if relative in copied:
            continue
        copied.add(relative)
        path = source / relative
        dest = target / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
        if relative.suffix != ".py":
            continue
        for module in imports(path, relative):
            parts = Path(*module.split("."))
            for directory in (parts, *parts.parents):
                init = directory / "__init__.py"
                if (source / init).is_file() and init not in copied:
                    pending.append(init)
            candidate = parts.with_suffix(".py")
            if (source / candidate).is_file() and candidate not in copied:
                pending.append(candidate)


def build():
    build_layers()
    build_logging_layer(ROOT / "build")
    sample = ROOT / "build/sample-api"
    with TemporaryDirectory(dir=sample.parent) as stage:
        with ZipFile(ROOT / "build/sample-api-layer.zip") as dependencies:
            dependencies.extractall(stage)
        sample_bundle = Path(stage) / "python"
        shutil.copytree(
            ROOT / "packages/sample_api/src/sample_api",
            sample_bundle / "sample_api",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        if sample.exists():
            shutil.rmtree(sample)
        sample_bundle.rename(sample)
    dest = ROOT / "build/lambda"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    from app.core.spec_yaml import dump_spec
    from sample_api.main import PRODUCTS

    sample_config = tomllib.loads((ROOT / "deploy/config/catalog-sample.toml").read_text())
    (dest / "catalog-sample.yaml").write_bytes(
        dump_spec(PRODUCTS[sample_config["product"]].openapi(), sort_keys=True).encode()
    )
    shutil.copytree(
        ROOT / "packages/backend/src/app", dest / "app", ignore=shutil.ignore_patterns("__pycache__")
    )
    from packages.tools.design import cedar

    cedar.generate(cedar.app.openapi(), dest / "app/authorization")
    shutil.copytree(
        ROOT / "packages/database/migrations",
        dest / "migrations",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copytree(
        ROOT / "packages/database/src/tsugite_db",
        dest / "tsugite_db",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copy(ROOT / "packages/database/alembic.ini", dest)
    shutil.copytree(
        ROOT / "packages/agent/src",
        dest,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    guide_path = Path("packages/frontend/src/web_app/content")
    (dest / guide_path).mkdir(parents=True)
    for name in ("guide_content.py", "guide_features.py", "guide_search.py", "portal_labels.py"):
        shutil.copy(ROOT / guide_path / name, dest / guide_path / name)
    auth = ROOT / "build/api-auth"
    if auth.exists():
        shutil.rmtree(auth)
    shutil.copytree(ROOT / "packages/api-auth/src", auth, ignore=shutil.ignore_patterns("__pycache__"))
    for shared in ("app", "tsugite_db"):
        shutil.copytree(dest / shared, auth / shared)
    bundle(
        dest,
        dest.parent / "backend",
        "app/main.py",
        [
            Path("app/authorization/portal.cedar"),
            Path("app/authorization/invocation.cedar"),
        ],
    )
    bundle(dest, dest.parent / "chat-worker", "app/core/chat_jobs.py")
    migration_files = [p.relative_to(dest) for p in (dest / "migrations").rglob("*.py")]
    bundle(
        dest,
        dest.parent / "migration",
        "app/migrate.py",
        [Path("alembic.ini"), Path("catalog-sample.yaml"), *migration_files],
    )
    bundle(
        auth,
        dest.parent / "authorizer",
        "api_auth/authorizer.py",
        [Path("app/authorization/invocation.cedar")],
    )
    for path in dest.rglob("__pycache__"):
        shutil.rmtree(path)


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    build()
