"""配布元のハッシュを照合し、ポータルとPuePyの実行環境を自前で配信する静的ファイルにまとめる。"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tomllib
from hashlib import sha256
from importlib.metadata import distribution
from importlib.util import find_spec
from itertools import product
from pathlib import Path
from typing import IO, Any
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from tinycss2 import parse_component_value_list
from tinycss2.ast import (
    CurlyBracketsBlock,
    FunctionBlock,
    IdentToken,
    ParenthesesBlock,
    SquareBracketsBlock,
)

ROOT = Path(__file__).resolve().parents[3]
if not __package__:
    sys.path.insert(0, str(ROOT))


DIST = ROOT / "packages/frontend/dist"
CACHE = ROOT / "build/vendor"
BUNDLES = {
    "pyscript": (
        "https://registry.npmjs.org/@pyscript/core/-/core-0.5.7.tgz",
        "fc4de6cccd05a17b36a0b02ea4b458c97415d0ce6796574b3a06d169c831bda1",
    ),
    "pyodide": (
        "https://registry.npmjs.org/pyodide/-/pyodide-0.27.7.tgz",
        "89d5d952675eb08e11286e52c7238f1248ce71726e896db9703e73bef23dc343",
    ),
    "cloudscape-fonts": (
        "https://registry.npmjs.org/@cloudscape-design/global-styles/-/global-styles-1.0.72.tgz",
        "2544913edab01735414143e23a596344da65f42733ca3129b0a1d3ac2b890510",
    ),
    "cloudscape": (
        "https://registry.npmjs.org/@cloudscape-design/design-tokens/-/design-tokens-3.0.119.tgz",
        "a71895b6c8a0e5f62a70b3969c4e8398d583a9568b83a544579b9be051bd7a48",
    ),
}


def cloudscape_tokens(css: str) -> list[str]:
    """Read var() references, including references inside nested functions and fallbacks."""
    names = set()
    pending = parse_component_value_list(css, skip_comments=True)
    while pending:
        token = pending.pop()
        if isinstance(token, FunctionBlock):
            args = token.arguments
            if token.lower_name == "var":
                first = next((arg for arg in args if arg.type != "whitespace"), None)
                if isinstance(first, IdentToken) and first.value.startswith("--cs-"):
                    names.add(first.value.removeprefix("--cs-"))
            pending.extend(args)
        elif isinstance(token, (ParenthesesBlock, SquareBracketsBlock, CurlyBracketsBlock)):
            pending.extend(token.content)
    return sorted(names)


def write_theme(definitions: dict[str, Any]) -> None:
    """Resolve only the official tokens that the Python portal's stylesheet consumes."""
    names = cloudscape_tokens((DIST / "ui.css").read_text(encoding="utf-8"))
    tables: dict[str, list[str]] = {"light": [], "dark": []}
    for name in names:
        value = definitions["tokens"][name]["$value"]
        for mode, table in tables.items():
            resolved = value if isinstance(value, str) else value.get(mode, value.get("comfortable"))
            if not isinstance(resolved, str):
                raise ValueError(f"Cloudscape token has no value for {name}/{mode}")
            table.append(f"  --cs-{name}: {resolved};")
    light = "\n".join(tables["light"])
    dark = "\n".join(tables["dark"])
    (DIST / "cloudscape.css").write_text(
        f":root {{color-scheme:light;\n{light}\n}}\n"
        f':root[data-mode="dark"] {{color-scheme:dark;\n{dark}\n}}\n'
        f'@media(prefers-color-scheme:dark) {{ :root:not([data-mode="light"]) {{color-scheme:dark;\n{dark}\n}} }}\n'
    )


def bundle_styles(source: Path, dist: Path) -> None:
    with (dist / "ui.css").open("a", encoding="utf-8") as bundle:
        # 既存シートのカスケードを保ち、追加シートはパス順に連結する。
        order = (
            "list_layout.css",
            "login.css",
            "guide.css",
            "listing_detail.css",
            "logs.css",
            "workspace.css",
        )
        rank = {name: index for index, name in enumerate(order)}
        for css in sorted(
            source.rglob("*.css"), key=lambda path: (rank.get(path.name, len(rank)), path)
        ):
            bundle.write("\n" + css.read_text(encoding="utf-8") + "\n")


def copy_app_modules(source: Path, dist: Path) -> dict[str, str]:
    """起動スクリプト以外を一括で取得し、元の階層に展開できるようにする。"""
    dist.mkdir(parents=True, exist_ok=True)
    with ZipFile(dist / "portal.zip", "w") as bundle:
        for src in sorted(source.rglob("*.py")):
            path = src.relative_to(source).as_posix()
            if path == "app.py":
                shutil.copyfile(src, dist / path)
            else:
                bundle.writestr(ZipInfo(path), src.read_bytes(), ZIP_DEFLATED)
    return {"/portal.zip": "./*"}


def archive_file(archive: tarfile.TarFile, member: tarfile.TarInfo) -> IO[bytes]:
    """通常ファイルとして選別したアーカイブの要素を開く。"""
    source = archive.extractfile(member)
    if source is None:
        raise ValueError(f"ファイルを展開できません: {member.name}")
    return source


def screen_projection() -> dict[str, list[str]]:
    """切り戻し時の旧APIが返す利用者属性についてCedarの画面判定を事前計算する。"""
    from app.authorization.policy import allowed_screens
    from app.core.auth import Actor

    projection = {}
    for flags in product((False, True), repeat=5):
        admin, provider, leader, auditor, interest = flags
        actor = Actor(
            subject="projection",
            projects=frozenset(),
            owners=frozenset({"project"} if provider else ()),
            leads=frozenset({"project"} if leader else ()),
            machine=False,
            admin=admin,
            auditor=auditor,
        )
        key = "".join("1" if flag else "0" for flag in flags)
        projection[key] = allowed_screens(actor, interest)
    return projection


def distribution_hashes(directory: Path) -> dict[str, str]:
    return {
        file.relative_to(directory).as_posix(): sha256(file.read_bytes()).hexdigest()
        for file in sorted(directory.rglob("*"))
        if file.is_file()
    }


def compare_distributions(first: Path, second: Path) -> list[str]:
    before, after = distribution_hashes(first), distribution_hashes(second)
    if not before or not after:
        raise ValueError("比較対象の配布ファイルがありません")
    return [
        f"{path}: " + ("追加" if path not in before else "欠落" if path not in after else "内容差")
        for path in sorted(before.keys() | after.keys())
        if before.get(path) != after.get(path)
    ]


def build(*, offline: bool = False) -> None:
    from packages.tools.design.guide_scope import write_references

    CACHE.mkdir(parents=True, exist_ok=True)
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(ROOT / "packages/frontend/public", DIST)
    source = ROOT / "packages/frontend/src/web_app"
    bundle_styles(source, DIST)
    for name, (url, digest) in BUNDLES.items():
        archive = CACHE / (name + ".tgz")
        if not archive.exists() or sha256(archive.read_bytes()).hexdigest() != digest:
            if offline:
                raise ValueError(f"固定したベンダー資材が未取得または不一致です: {name}")
            subprocess.run(["curl", "-fsSL", "--retry", "3", url, "-o", str(archive)], check=True)
        if sha256(archive.read_bytes()).hexdigest() != digest:
            raise ValueError(f"配布物のハッシュが一致しません: {name}")
        with tarfile.open(archive) as tar:
            for member in tar.getmembers():
                path = Path(member.name)
                if not member.isfile() or path.name.endswith(".map"):
                    continue
                if name == "cloudscape" and path.name == "index-visual-refresh.json":
                    with archive_file(tar, member) as file:
                        write_theme(json.load(file))
                selected = (
                    name == "pyscript"
                    and path.parent == Path("package/dist")
                    or name == "pyodide"
                    and path.suffix in {".js", ".mjs", ".wasm", ".json", ".zip"}
                    or name == "cloudscape"
                    and path.name == "NOTICE"
                    or name == "cloudscape-fonts"
                    and path.name in ("fonts.css", "NOTICE", "THIRD-PARTY-LICENSES.txt")
                )
                if selected or path.name.lower().startswith("license") and len(path.parts) == 2:
                    dest = DIST / "vendor" / name / path.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with dest.open("wb") as file:
                        with archive_file(tar, member) as stream:
                            shutil.copyfileobj(stream, file)
    files = {}
    for package in ("puepy", "segno", "tsugite_logging"):
        spec = find_spec(package)
        if spec is None or spec.origin is None:
            raise RuntimeError(f"{package}のインストール先が見つかりません")
        vendor = DIST / "vendor" / package
        vendor.mkdir(parents=True, exist_ok=True)
        for src in sorted(Path(spec.origin).parent.glob("*.py")):
            shutil.copy(src, vendor / src.name)
            files[f"/vendor/{package}/{src.name}"] = f"./{package}/{src.name}"
        wheel = distribution(package)
        for package_file in wheel.files or ():
            if package_file.name.upper() == "LICENSE":
                shutil.copy(str(wheel.locate_file(package_file)), vendor / "LICENSE")
    markdown = distribution("mistune")
    with ZipFile(DIST / "vendor/mistune.zip", "w") as bundle:
        for module_file in sorted(markdown.files or ()):
            if module_file.parts[0] == "mistune" and module_file.suffix == ".py":
                target = module_file.relative_to("mistune").as_posix()
            elif module_file.name == "LICENSE":
                target = "LICENSE"
            else:
                continue
            bundle.writestr(ZipInfo(target), module_file.read_binary(), ZIP_DEFLATED)
    files["/vendor/mistune.zip"] = "./mistune/*"
    write_references(DIST / "guide-reference")
    files.update(copy_app_modules(source, DIST))
    (DIST / "screen_projection.json").write_text(json.dumps(screen_projection()))
    files["/screen_projection.json"] = "./screen_projection.json"
    (DIST / "pyscript.json").write_text(
        json.dumps({"interpreter": "/vendor/pyodide/pyodide.mjs", "files": files})
    )
    cfg = tomllib.loads((ROOT / "deploy/config/http.toml").read_text())
    if revision := os.getenv("TSUGITE_GUIDE_REVISION"):
        if len(revision) != 40 or set(revision) - set("0123456789abcdef"):
            raise ValueError("操作動画の照合には配備コミットを指定してください")
        if not json.loads((ROOT / "deploy/rollback.json").read_bytes()):
            cfg["guide_revision"] = revision
    (DIST / "entry.json").write_text(json.dumps(cfg))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--offline", action="store_true")
    options.add_argument("--compare", type=Path, nargs=2)
    args = parser.parse_args()
    if args.compare:
        differences = compare_distributions(*args.compare)
        if differences:
            raise SystemExit("\n".join(differences))
        print("全配布ファイルの相対パスとSHA-256が一致しました")
    else:
        build(offline=args.offline)
