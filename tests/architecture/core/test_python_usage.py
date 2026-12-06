"""新しく孤立した関数を区別し、公開契約・動的登録・既存警告を保護する。"""

import subprocess
import sys

from . import python_usage


def test_local_cycles_and_registered_functions():
    """入口のない相互再帰を検出し、コールバック・公開関数・登録済みの入口を保つ。"""
    source = """
def endpoint():
    def first(): return second()
    def second(): return first()
    def callback(): return 1
    return register(callback)
def _dependency(): return 1
@router.get("/")
async def _route(value=Depends(_dependency)): return value
@pytest.fixture
def _registered(): return 2
def lambda_handler(event, context): return _dependency()
def public_wrapper(): return lambda_handler({}, None)
"""
    found = python_usage.inspect_sources({"packages/app.py": source})
    assert {key[1] for key in found} == {"endpoint.first", "endpoint.second"}
    assert all(finding.blocking for finding in found.values())


def test_dynamic_and_test_only_findings():
    """名前空間への動的アクセスとテスト専用の参照は要レビューにとどめる。"""
    source = """
def _tested(): return 1
def build(key):
    def hidden(): return 1
    return locals()[key]()
def _exported(): return 2
__all__ = ["_exported"]
"""
    found = python_usage.inspect_sources(
        {"packages/app.py": source, "tests/test_app.py": "from app import _tested\n_tested()"}
    )
    assert set(found) == {("packages/app.py", "build.hidden"), ("packages/app.py", "_tested")}
    assert all(not item.blocking for item in found.values())
    assert "テスト側" in found["packages/app.py", "_tested"].reason


def test_private_imports_respect_owner_and_reachability():
    """別モジュール間の孤立した循環を検出し、同名関数の別名利用を正しい所有元に結ぶ。"""
    sources = {
        "packages/left.py": "from right import _back as again\ndef _step(): return again()",
        "packages/right.py": "import left as other\ndef _back(): return other._step()",
        "packages/live.py": "def _step(): return 1",
        "packages/entry.py": "from .live import _step as run\ndef api(): return run()",
    }
    found = python_usage.inspect_sources(sources)
    assert set(found) == {("packages/left.py", "_step"), ("packages/right.py", "_back")}
    assert all(not item.blocking for item in found.values())
    sources["packages/entry.py"] += "\nfrom left import _step\nactive = _step"
    assert not python_usage.inspect_sources(sources)


def test_git_diff_reports_only_newly_isolated_functions(tmp_path, monkeypatch, capsys):
    """Git差分から追加と最後の参照削除を検出し、既存警告の行移動を無視する。"""
    monkeypatch.chdir(tmp_path)
    subprocess.run(["git", "init", "-q"], check=True)
    package = tmp_path / "packages"
    package.mkdir()
    app = package / "app.py"
    app.write_text("def _old(): pass\ndef _used(): pass\n", encoding="utf-8")
    caller = package / "entry.py"
    caller.write_text("from app import _used\n_used()\n", encoding="utf-8")

    def commit():
        subprocess.run(["git", "add", "."], check=True)
        subprocess.run(
            ["git", "-c", "user.name=CI", "-c", "user.email=ci@example.org", "commit", "-qm", "検査"],
            check=True,
        )

    commit()
    caller.unlink()
    app.write_text(
        "\n" + app.read_text(encoding="utf-8") + "def run():\n    def unused(): pass\n",
        encoding="utf-8",
    )
    commit()
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(sys, "argv", ["python_usage", "--base", "HEAD^"])
    assert python_usage.main() == 1
    report = capsys.readouterr().out
    assert "要レビュー packages/app.py:3 _used" in report
    assert "CI違反 packages/app.py:5 run.unused" in report
    assert "_old" not in report
    assert report.strip() in summary.read_text(encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["python_usage", "--base", "HEAD"])
    assert python_usage.main() == 0
