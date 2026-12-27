"""稼働タグと直近の異なるスキーマを選び、配備対象の実装・依存・移行版を照合する。"""

import json
import os
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from tests.support.portal_server import ROOT


def git(*args):
    return subprocess.check_output(["git", *args], text=True, cwd=ROOT).strip()


def recorded_version(ref):
    files = git("ls-tree", "--name-only", ref + ":packages/database/migrations/versions")
    numbers = sorted(re.findall(r"^v([0-9]+)_.*\.py$", files, re.M))
    if numbers != [f"{i:03}" for i in range(1, len(numbers) + 1)] or not numbers:
        raise ValueError(f"{ref}: 移行版の列挙に失敗しました")
    return numbers[-1]


def release_tags(base):
    tags = git("tag", "--merged", base, "--sort=-v:refname", "-l", "lambda/backend/v*").splitlines()
    if not tags:
        raise ValueError("比較元に公開タグがありません")
    pins = json.loads(git("show", f"{base}:deploy/rollback.json"))
    active = "lambda/backend/v" + str(pins["backend"]) if "backend" in pins else tags[0]
    if active not in tags or not re.fullmatch(r"lambda/backend/v[1-9]\d*", active):
        raise ValueError("切り戻し先の公開元を特定できません")
    candidates = {"deployed": active}
    current = recorded_version("HEAD")
    # 直前の版とDDLが同じ場合にも、実在する移行の前後で互換性のある組とない組を試す。
    for tag in [active, *tags]:
        if recorded_version(tag) != current:
            if tag != active:
                candidates["previous_schema"] = tag
            break
    else:
        raise ValueError("移行前の公開版がありません")
    return candidates


def database_revision(root):
    """版番号はファイル名から推測せず、対象版自身のAlembicで調べる。"""
    if root == ROOT:
        return ScriptDirectory.from_config(Config("packages/database/alembic.ini")).get_current_head()
    result = subprocess.check_output(
        [
            root / ".venv/bin/python",
            "-c",
            "from alembic.config import Config\n"
            "from alembic.script import ScriptDirectory\n"
            "print(ScriptDirectory.from_config(Config('packages/database/alembic.ini')).get_current_head())",
        ],
        cwd=root,
        text=True,
    ).strip()
    if not re.fullmatch(r"[0-9]{3}", result):
        raise ValueError("比較元の版が不明です")
    return result


@contextmanager
def released(root: Path, tag):
    sha = git("rev-parse", tag + "^{commit}")
    git("worktree", "add", "--detach", str(root), sha)
    try:
        # 呼び出し側の仮想環境・検索パス・外部DBの設定は継承しない。
        env = {
            k: v
            for k, v in os.environ.items()
            if k
            not in {
                "PYTHONPATH",
                "VIRTUAL_ENV",
                "DATABASE_URL",
                "DSQL_HOST",
                "DSQL_USER",
                "AWS_LAMBDA_FUNCTION_NAME",
            }
        }
        subprocess.run(["uv", "sync", "--locked", "--all-packages"], cwd=root, env=env, check=True)
        # 初回の読み込みと起動を分ける。古い版の依存不一致はHTTP待ちに入る前に検出する。
        python = root / ".venv/bin/python"
        subprocess.run(
            [python, "-c", "import app.main"],
            cwd=root,
            env=env | {"TSUGITE_DEMO": "1", "DATABASE_URL": "sqlite://"},
            check=True,
        )
        yield {"root": root, "python": str(python)}, sha
    finally:
        git("worktree", "remove", "--force", str(root))


def check_compatibility(before, after):
    """既存列・一意性・既定値を維持し、旧版から省略可能な新列だけを許す。"""
    for name, table in before.items():
        if name not in after:
            raise ValueError(f"{name}: 旧版の表を廃止できません")
        actual = after[name]
        for col, contract in table["columns"].items():
            if contract != actual["columns"].get(col):
                raise ValueError(f"{name}.{col}: 列が非互換です")
        for col in actual["columns"].keys() - table["columns"].keys():
            _, optional, default = actual["columns"][col]
            if not optional and default is None:
                raise ValueError(f"{name}.{col}: 旧版の書込みに必須の列です")
        for kind in ("primary", "unique", "foreign", "checks"):
            if table[kind] != actual[kind]:
                raise ValueError(f"{name}: 制約の互換性を確認できません")
        if any(index not in actual["indexes"] for index in table["indexes"]):
            raise ValueError(f"{name}: 旧版の索引がありません")


def allow_retirement(*, reconciled, switched, rollback_open, verified_backup):
    if not reconciled or not switched or rollback_open or not verified_backup:
        raise ValueError("旧列廃止には全行照合、読取切替、旧版の停止と退避の復元確認が必要です")
