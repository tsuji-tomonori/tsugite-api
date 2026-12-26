"""Verify の Ubuntu ランナーで Chromium の導入だけを公式 APT に分離する。"""

import os
import platform
import re
import stat
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

SOURCES = Path("/etc/apt/sources.list.d/ubuntu.sources")
MIRRORS = Path("/etc/apt/apt-mirrors.txt")
KEY = Path("/usr/share/keyrings/ubuntu-archive-keyring.gpg")
LISTS = Path("/var/lib/apt/tsugite-chromium-lists")
PLAYWRIGHT = "1.65.2"
SUITES = {"noble", "noble-updates", "noble-backports", "noble-security"}
COMPONENTS = {"main", "restricted", "universe", "multiverse"}
DIRECT_MIRROR = re.compile(
    r"https?://(?:(?:[a-z0-9-]+\.(?:ec2\.)?)?archive|security)\.ubuntu\.com/ubuntu/?"
)
# Microsoft Playwright v1.65.2 nativeDeps.ts の ubuntu24.04-x64 の tools と chromium。
PACKAGES = (
    "xvfb",
    "fonts-noto-color-emoji",
    "fonts-unifont",
    "libfontconfig1",
    "libfreetype6",
    "xfonts-cyrillic",
    "xfonts-scalable",
    "fonts-liberation",
    "fonts-ipafont-gothic",
    "fonts-wqy-zenhei",
    "fonts-tlwg-loma-otf",
    "fonts-freefont-ttf",
    "libasound2t64",
    "libatk-bridge2.0-0t64",
    "libatk1.0-0t64",
    "libatspi2.0-0t64",
    "libcairo2",
    "libcups2t64",
    "libdbus-1-3",
    "libdrm2",
    "libgbm1",
    "libglib2.0-0t64",
    "libnspr4",
    "libnss3",
    "libpango-1.0-0",
    "libx11-6",
    "libxcb1",
    "libxcomposite1",
    "libxdamage1",
    "libxext6",
    "libxfixes3",
    "libxkbcommon0",
    "libxrandr2",
)


def trusted_path(path: Path, *, directory: bool = False) -> None:
    """管理者所有の正本以外を特権 APT に渡さない。"""
    info = path.lstat()
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if info.st_uid or info.st_mode & 0o022 or not kind(info.st_mode):
        raise ValueError(f"管理者専用の通常パスではありません: {path}")


def ubuntu_stanzas(text: str) -> list[dict[str, str]]:
    """対象の deb822 を構文どおりの段落に分け、未知の設定を拒否する。"""
    stanzas: list[dict[str, str]] = [{}]
    for line in text.splitlines():
        if not line.strip():
            if stanzas[-1]:
                stanzas.append({})
            continue
        if line.startswith("#"):
            continue
        key, separator, value = line.partition(":")
        name = key.lower()
        if (
            not separator
            or name not in {"types", "uris", "suites", "components", "signed-by", "architectures"}
            or name in stanzas[-1]
            or not value.strip()
        ):
            raise ValueError(f"未確認の Ubuntu APT 設定: {key}")
        stanzas[-1][name] = value.strip()
    return [stanza for stanza in stanzas if stanza]


def validate_sources(text: str, mirrors: str | None) -> None:
    """既存の Ubuntu 配布先をすべて使用でき、他配布元と検証緩和がないことを確かめる。"""
    available = set()
    for stanza in ubuntu_stanzas(text):
        suites = set(stanza.get("suites", "").split())
        origins = stanza.get("uris", "").split()
        if (
            not suites
            or not suites <= SUITES
            or set(stanza.get("components", "").split()) != COMPONENTS
            or stanza.get("signed-by") != str(KEY)
            or stanza.get("types") not in {"deb", "deb deb-src"}
            or stanza.get("architectures", "amd64") != "amd64"
            or not origins
        ):
            raise ValueError("必要な Ubuntu の署名・配布区分・コンポーネントが一致しません")
        for origin in origins:
            if DIRECT_MIRROR.fullmatch(origin):
                continue
            if origin != f"mirror+file:{MIRRORS}" or mirrors is None:
                raise ValueError("Ubuntu 公式以外の配布先です")
            lines = [line.split() for line in mirrors.splitlines() if line.strip()]
            if not lines or not all(
                DIRECT_MIRROR.fullmatch(fields[0])
                and (
                    len(fields) == 1
                    or (len(fields) == 2 and re.fullmatch(r"priority:[0-9]+", fields[1]))
                )
                for fields in lines
            ):
                raise ValueError("Ubuntu 公式以外のミラーを指定しています")
        available.update(suites)
    if available != SUITES:
        raise ValueError("必要な Ubuntu の配布区分が揃っていません")


def install(playwright: tuple[str, ...]) -> None:
    """Ubuntu の索引、依存導入、ブラウザー、依存再検査の失敗をそのまま返す。"""
    if "APT_CONFIG" in os.environ:
        raise ValueError("ブラウザー専用APTに環境変数 APT_CONFIG は指定できません")
    apt = (
        "/usr/bin/apt-get",
        "-o",
        f"Dir::Etc::SourceList={SOURCES}",
        "-o",
        "Dir::Etc::SourceParts=-",
        "-o",
        f"Dir::State::Lists={LISTS}",
        "-o",
        "Dir::Cache::pkgcache=",
        "-o",
        "Dir::Cache::srcpkgcache=",
        "-o",
        "APT::Get::AllowUnauthenticated=false",
        "-o",
        "Acquire::AllowInsecureRepositories=false",
        "-o",
        "Acquire::AllowDowngradeToInsecureRepositories=false",
        "-o",
        "Acquire::Check-Valid-Until=true",
        "-o",
        "Acquire::Check-Date=true",
    )
    privileged = ("/usr/bin/sudo", "--", *apt)
    install_args = ("--no-install-recommends", *PACKAGES)
    subprocess.run((*privileged, "-o", "APT::Update::Error-Mode=any", "update"), check=True)
    subprocess.run((*privileged, "install", "-y", *install_args), check=True)
    subprocess.run((*playwright, "install", "chromium", "--only-shell"), check=True)
    # Playwright の install-deps --dry-run と同じ未導入判定を、同じ専用索引で行う。
    simulation = subprocess.run(
        (*apt, "install", "-s", *install_args),
        check=True,
        stdout=subprocess.PIPE,
        text=True,
        env={**os.environ, "LC_ALL": "C"},
    )
    if any(line.startswith("Inst ") for line in simulation.stdout.splitlines()):
        raise ValueError(f"Chromium の APT 依存が残っています:\n{simulation.stdout}")


def main() -> None:
    """既定の hosted Ubuntu x64 でだけ限定 APT 導入を実行する。"""
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
        or os.environ.get("GITHUB_JOB") != "browser"
        or sys.platform != "linux"
        or platform.machine() != "x86_64"
        or platform.freedesktop_os_release().get("ID") != "ubuntu"
        or platform.freedesktop_os_release().get("VERSION_ID") != "24.04"
        or version("playwright") != PLAYWRIGHT
    ):
        raise SystemExit(f"公式 Ubuntu 24.04 x64 と固定 Playwright {PLAYWRIGHT} が必要です")
    try:
        for directory in (SOURCES.parent, MIRRORS.parent, KEY.parent, LISTS.parent):
            trusted_path(directory, directory=True)
        trusted_path(SOURCES)
        trusted_path(KEY)
        if LISTS.exists() or LISTS.is_symlink():
            raise ValueError("空のブラウザー専用APT索引が必要です")
        text = SOURCES.read_text(encoding="utf-8")
        mirrors = None
        if f"mirror+file:{MIRRORS}" in text:
            trusted_path(MIRRORS)
            mirrors = MIRRORS.read_text(encoding="utf-8")
        validate_sources(text, mirrors)
        install((sys.executable, "-m", "playwright"))
    except (OSError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc
    except subprocess.CalledProcessError as exc:
        raise SystemExit(exc.returncode) from exc


if __name__ == "__main__":
    main()
