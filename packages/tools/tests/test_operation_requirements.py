"""公開操作の差分と、要件ごとの受入テスト参照を照合する。"""

from pathlib import Path

import pytest
from fastapi import FastAPI
from pydantic import BaseModel

from packages.tools.design.operation_requirements import application_operations, check_links

ITEM = Path("docs/requirements/items/操作.md")
CASE = "packages/backend/tests/test_api.py::test_use"


def test_each_changed_operation_requires_its_acceptance():
    """二つ目の操作の要件欠落を検出し、廃止操作にも変更原本内の受入先を求める。"""
    before = {"portal/old": "以前", "portal/b": "以前"}
    after = {"portal/a": "追加", "portal/b": "変更"}
    body = f"### 受入テスト\n\n- 受入テスト `{CASE}`\n- 公開操作 `portal/a` → `{CASE}`\n"
    items = {ITEM: body}
    with pytest.raises(ValueError, match="portal/b、portal/old"):
        check_links(before, after, items, {ITEM})
    items[ITEM] += f"- 廃止操作 `portal/old` → `{CASE}`\n- 公開操作 `portal/b` → `{CASE}`\n"
    check_links(before, after, items, {ITEM})
    with pytest.raises(ValueError, match="変更した要件"):
        check_links(before, after, items, set())
    for wrong in ("- 公開操作 `portal/old`", "- 廃止操作 `portal/missing` → `test_absent`"):
        with pytest.raises(ValueError, match="操作"):
            check_links(before, after, {ITEM: items[ITEM] + wrong}, {ITEM})


def test_contract_includes_referenced_schema_and_handler():
    """参照モデルの制約と公開関数の処理を識別し、公開対象外のルートを除外する。"""

    class PublicResult(BaseModel):
        count: int

    def count():
        return {"count": 1}

    def other():
        return {"count": 2}

    def operations(handler):
        app = FastAPI()
        app.get("/visible", operation_id="count", response_model=PublicResult)(handler)
        app.get("/hidden", include_in_schema=False)(other)
        first = application_operations("portal", app)
        app.openapi()["components"]["schemas"]["PublicResult"]["properties"]["count"]["minimum"] = 3
        return first, application_operations("portal", app)

    first, changed = operations(count)
    assert first.keys() == {"portal/count"}
    assert first != changed
    assert first != operations(other)[0]


def test_compare_uses_the_merge_base_and_cleans_worktree(tmp_path, monkeypatch):
    """両コミットを別の作業ツリーで読み取り、未対応の追加操作で失敗しても比較元を片付ける。"""
    import json
    import subprocess

    from packages.tools.design.operation_requirements import compare, git

    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    git("config", "user.email", "test@example.invalid")
    git("config", "user.name", "Test")
    ITEM.parent.mkdir(parents=True)
    ITEM.write_text(f"### 受入テスト\n\n- 受入テスト `{CASE}`\n")
    manifest = Path("manifest.json")
    manifest.write_text("{}")
    git("add", ".")
    git("commit", "-qm", "初期状態")
    base = git("rev-parse", "HEAD").strip()
    manifest.write_text(json.dumps({"portal/new": "追加"}))
    git("add", ".")
    git("commit", "-qm", "操作を追加")
    check_output = subprocess.check_output

    def run(command, **options):
        if command[0] == "uv":
            return (options["cwd"] / manifest).read_bytes()
        return check_output(command, **options)

    monkeypatch.setattr(subprocess, "check_output", run)
    with pytest.raises(ValueError, match="portal/new"):
        compare(base)
    assert git("worktree", "list", "--porcelain").count("worktree ") == 1
    ITEM.write_text(ITEM.read_text() + f"- 公開操作 `portal/new` → `{CASE}`\n")
    git("add", ".")
    git("commit", "-qm", "受入先を記録")
    compare(base)
