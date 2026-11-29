"""過去の要件監査で漏れた追加と共有テストの変更をGit履歴で再現する。"""

import subprocess
from pathlib import Path

import pytest

from packages.tools.design.acceptance_history import compare

NODE = "tests/e2e/browser/test_workspace.py::test_retire"


@pytest.fixture
def repository(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    for key, value in (("user.name", "Test"), ("user.email", "audit@example.invalid")):
        subprocess.run(["git", "config", key, value], check=True)

    def commit(files):
        for name, body in files.items():
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
        subprocess.run(["git", "add", "."], check=True)
        subprocess.run(["git", "commit", "-qm", "fix: 運用の変更"], check=True)
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()

    return commit


def item(number, node):
    return (
        f"# 要件\n<!-- REQ-{number} -->\n\n### 受入テスト\n\n- 受入テスト `{node}`\n"
        "\n### 変更履歴\n\n- 2026-11-25 初回の要件。\n"
    )


def test_orphan_journey_cannot_pass_with_unrelated_requirement(repository):
    """組織削除のE2Eを追加すると、別の要件を同時に編集しても未登録として検出する。"""
    base = repository({"README.md": "初期状態"})
    path = "docs/requirements/items/組織.md"
    test_file = NODE.partition("::")[0]
    other = NODE.replace("test_retire", "test_list")
    code = "def test_retire():\n    assert True\n\ndef test_list():\n    assert True\n"
    head = repository({test_file: code, path: item("001", other)})
    assert compare(base, head) == [f"要件に未登録のE2E　{NODE}"]
    head = repository(
        {path: item("001", other).replace("### 変更履歴", f"- 受入テスト `{NODE}`\n\n### 変更履歴")}
    )
    assert compare(base, head) == []


def test_history_requires_each_owning_requirement(repository):
    """12商品から24商品への期待値変更は、同じ検査を参照する全要件に新しい理由を求める。"""
    node = "packages/sample_api/tests/test_products.py::test_contracts"
    file = node.partition("::")[0]
    first, second = (f"docs/requirements/items/{n}.md" for n in ("商品", "環境"))
    code = 'def test_contracts():\n    """商品数を確認する。"""\n    assert len(products) == 12\n'
    base = repository({file: code, first: item("001", node), second: item("002", node)})
    head = repository({file: code.replace("商品数", "登録件数") + "\n"})
    assert compare(base, head) == []
    reason = "- 2026-11-29 商品を追加した。\n"
    head = repository({first: item("001", node) + reason, file: code.replace("12", "24")})
    assert compare(base, head) == [
        f"REQ-002: 受入テストの変更を要件の変更履歴に記録してください　{node}"
    ]
    head = repository({second: item("002", node) + reason})
    assert compare(base, head) == []


def test_deployed_test_requires_its_actual_deployment_link(repository):
    """配備後のテストをPR受入と区別し、廃止した配備先テストの参照が残れば検出する。"""
    file = "tests/e2e/deployed/test_portal.py"
    node = file + "::test_health"
    path = "docs/requirements/items/入口.md"
    base = repository({"README.md": "初期状態"})
    head = repository({file: "async def test_health():\n    assert True\n", path: item("001", node)})
    with pytest.raises(ValueError, match="実行環境"):
        compare(base, head)
    head = repository({path: item("001", node).replace("- 受入テスト", "- 配備後テスト")})
    assert compare(base, head) == []
    removed = repository({file: '"""実環境のテスト。"""\n'})
    assert f"検証先が存在しません　{node}" in compare(head, removed)


def test_implementation_change_without_test_change_requires_history(repository):
    """商品台帳の整形だけなら通り、テストを変えずに商品を追加した場合も参照元の理由を求める。"""
    path = "docs/requirements/items/商品.md"
    source = "docs/examples/marketplace.json"
    body = f"# 商品\n<!-- REQ-088 -->\n\n### 受入テスト\n\n- 実装原本 `{source}`\n\n### 変更履歴\n"
    base = repository({source: '["在庫"]', path: body})
    head = repository({source: '[ "在庫" ]'})
    assert compare(base, head) == []
    head = repository({source: '["在庫","配送"]'})
    assert compare(base, head) == [
        f"REQ-088: 実装原本の変更を要件の変更履歴に記録してください　{source}"
    ]
    head = repository({path: body + "- 2026-11-29 配送商品を追加した。\n"})
    assert compare(base, head) == []
