"""公開操作の差分と、要件ごとの受入テスト参照を照合する。"""

import importlib
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from pydantic import BaseModel

from packages.tools.design.operation_requirements import application_operations, check_links, snapshot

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
    """スキーマの制約変更と、非掲載ルートの処理変更の影響先を区別する。"""

    class PublicResult(BaseModel):
        count: int

    def count():
        return {"count": 1}

    def other():
        return {"count": 2}

    def operations(handler, hidden=other):
        app = FastAPI()
        app.get("/visible", operation_id="count", response_model=PublicResult)(handler)
        app.api_route("/hidden", methods=["GET", "POST"], include_in_schema=False)(hidden)
        first = application_operations("portal", app)
        app.openapi()["components"]["schemas"]["PublicResult"]["properties"]["count"]["minimum"] = 3
        return first, application_operations("portal", app)

    first, changed = operations(count)
    hidden_names = {"portal/GET /hidden", "portal/POST /hidden"}
    assert first.keys() == {"portal/count"} | hidden_names
    assert {key for key in first if first[key] != changed[key]} == {"portal/count"}
    different_visible, _ = operations(other)
    different_hidden, _ = operations(count, count)
    assert {key for key in first if first[key] != different_visible[key]} == {"portal/count"}
    assert {key for key in first if first[key] != different_hidden[key]} == hidden_names


def test_contract_follows_called_helpers_only(tmp_path, monkeypatch):
    """別ファイルの共通関数は追跡し、未使用関数と整形だけの変更を操作差分から除外する。"""
    package = tmp_path / "operation_fixture"
    package.mkdir()
    (package / "__init__.py").write_text("")
    shared = package / "shared.py"
    routes = package / "routes.py"
    routes.write_text("from . import shared\n\ndef endpoint():\n    return {'count': shared.count()}\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.chdir(tmp_path)

    def operations(source):
        shared.write_text(source)
        importlib.invalidate_caches()
        for name in ("operation_fixture.routes", "operation_fixture.shared", "operation_fixture"):
            sys.modules.pop(name, None)
        endpoint = importlib.import_module("operation_fixture.routes").endpoint
        app = FastAPI()
        app.get("/visible", operation_id="count")(endpoint)
        return application_operations("portal", app)

    base = operations(
        "def value():\n    return 1\n\ndef count():\n    return value()\n\ndef unused():\n    return 1\n"
    )
    formatting = operations(
        "def value():\n    return (1)\n\ndef count():\n    return value()\n\ndef unused():\n    return 1\n"
    )
    unrelated = operations(
        "def value():\n    return 1\n\ndef count():\n    return value()\n\ndef unused():\n    return 2\n"
    )
    changed = operations(
        "def value():\n    return 2\n\ndef count():\n    return value()\n\ndef unused():\n    return 1\n"
    )
    assert base == formatting == unrelated
    assert base != changed


def test_registered_gateway_probe_and_default_mount():
    """五つの転送メソッド、接続確認、旧在庫パスを実際のアプリの登録から取得する。"""
    operations = snapshot()
    gateway = "/api/invoke/{key}/{environment}/{project}/{tail:path}"
    assert {key for key in operations if key.endswith(f" {gateway}")} == {
        f"portal/{method} {gateway}" for method in ("GET", "POST", "PUT", "PATCH", "DELETE")
    }
    assert "sample/HEAD /" in operations
    original = {key.split("/", 1)[1] for key in operations if key.startswith("warehouse-stock/")}
    default = {key.split("/", 1)[1] for key in operations if key.startswith("sample-root/")}
    assert original == default and "list_items_items_get" in original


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
