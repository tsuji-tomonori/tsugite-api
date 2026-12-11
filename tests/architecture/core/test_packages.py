"""パッケージの追加時にもテストの配置、依存の取得先、カバレッジ設定とファイルの説明を検査する。"""

import ast
import tomllib

from .project import ROOT, has_japanese_module_docstring, project_files
from .test_case_descriptions import case_functions


def test_packages_have_collected_tests_and_metadata():
    """全パッケージがuvワークスペースに属し、単体テストと固有のアーキテクチャテストを持つ。"""
    tool = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]
    members = {path for pattern in tool["uv"]["workspace"]["members"] for path in ROOT.glob(pattern)}
    suites = tool["pytest"]["ini_options"]["testpaths"]
    assert "tests/architecture" in suites
    for package in sorted((ROOT / "packages").iterdir()):
        if not package.is_dir() or package.name.startswith((".", "__")):
            continue
        assert package in members, package
        metadata = tomllib.loads((package / "pyproject.toml").read_text())["project"]
        assert all(metadata.get(key) for key in ("name", "version", "requires-python")), package
        suite = package / "tests"
        assert suite.relative_to(ROOT).as_posix() in suites, suite
        for directory in (suite, ROOT / "tests/architecture" / package.name):
            assert any(
                list(case_functions(file))
                for file in project_files(directory, ".py")
                if file.match("test_*.py") or file.match("*_test.py")
            ), f"{directory}: テスト関数がありません"
        for source in project_files(package, ".py"):
            if "tests" in source.relative_to(package).parts:
                continue
            assert any(
                source.is_relative_to(ROOT / root) for root in tool["coverage"]["run"]["source"]
            ), source


def test_workspace_coverage_floor():
    """全パッケージの行カバレッジの下限を90%以上に設定する。"""
    tool = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]
    limits = tool["tsugite"]["unit-coverage"]
    assert 90 <= limits["line"] <= 100


def test_workspace_branch_floor():
    """全パッケージで分岐を計測し、分岐カバレッジの下限を85%以上に設定する。"""
    tool = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]
    assert tool["coverage"]["run"]["branch"] is True
    assert 85 <= tool["tsugite"]["unit-coverage"]["branch"] <= 100


def test_workspace_package_index():
    """ワークスペースが使う既定のパッケージ取得先をPyPIに固定する。"""
    tool = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]
    assert [i["url"].rstrip("/") for i in tool["uv"]["index"] if i.get("default")] == [
        "https://pypi.org/simple"
    ]


def test_python_files_start_with_japanese_purpose():
    """Pythonの実装と型定義の冒頭に、役割を示す日本語のモジュール説明が一つだけある。"""
    invalid = [
        path.relative_to(ROOT)
        for suffix in (".py", ".pyi")
        for path in project_files(ROOT, suffix)
        if not has_japanese_module_docstring(path.read_text(encoding="utf-8"))
    ]
    assert not invalid, invalid


def _truthy_literal(expr: ast.expr) -> bool:
    """名前や関数は評価せず、リテラルだけの真の条件を識別する。"""
    try:
        return bool(ast.literal_eval(expr))
    except TypeError, ValueError:
        return False


def test_unit_assertions_check_observations():
    """どの単体テストでも定数だけのassertや同一式同士の等価比較を検出する。"""
    invalid = []
    for package in (ROOT / "packages").glob("*/tests"):
        for path in project_files(package, ".py"):
            for node in ast.walk(ast.parse(path.read_bytes())):
                if not isinstance(node, ast.Assert):
                    continue
                expr = node.test
                constant = _truthy_literal(expr)
                identical = (
                    isinstance(expr, ast.Compare)
                    and len(expr.ops) == 1
                    and isinstance(expr.ops[0], ast.Eq)
                    and ast.dump(expr.left) == ast.dump(expr.comparators[0])
                )
                if constant or identical:
                    invalid.append(f"{path.relative_to(ROOT)}:{node.lineno}")
    assert not invalid, invalid


def test_unit_assertion_guard_rejects_no_observation(tmp_path, monkeypatch):
    """実測値との比較は受理し、常に真のリテラルと同一式の等号比較は拒否する。"""
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    source = tmp_path / "packages/example/tests/test_observation.py"
    source.parent.mkdir(parents=True)
    source.write_text("assert result == expected\nassert count > 0\n", encoding="utf-8")
    test_unit_assertions_check_observations()
    source.write_text(
        'assert True\nassert (1, 2)\nassert ["present"]\nassert {"state": 1}\nassert result == result\n',
        encoding="utf-8",
    )
    message = ""
    try:
        test_unit_assertions_check_observations()
    except AssertionError as error:
        message = str(error)
    assert all(
        f"packages/example/tests/test_observation.py:{line}" in message for line in range(1, 6)
    ), f"[unit-assertions-observe-results] {message}"


def test_workspace_rejects_out_of_range_line_floor(tmp_path, monkeypatch):
    """行カバレッジの90と100を許可し、89や101の設定を拒否する。"""
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    config = tmp_path / "pyproject.toml"
    for limit in (90, 100, 89, 101):
        config.write_text(f"[tool.tsugite.unit-coverage]\nline = {limit}\n", encoding="utf-8")
        rejected = False
        try:
            test_workspace_coverage_floor()
        except AssertionError:
            rejected = True
        assert rejected is (limit in (89, 101)), f"[workspace-line-floor-bounds] line={limit}"


def test_workspace_requires_package_specific_architecture_tests(tmp_path, monkeypatch):
    """新しいパッケージは、単体テストだけでは合格せず固有のアーキテクチャテストも必要とする。"""
    monkeypatch.setitem(globals(), "ROOT", tmp_path)
    (tmp_path / "pyproject.toml").write_text(
        '[tool.uv.workspace]\nmembers = ["packages/*"]\n'
        '[tool.pytest.ini_options]\ntestpaths = ["tests/architecture", "packages/example/tests"]\n'
        '[tool.coverage.run]\nsource = ["packages/example/src"]\n',
        encoding="utf-8",
    )
    package = tmp_path / "packages/example"
    unit = package / "tests/test_example.py"
    unit.parent.mkdir(parents=True)
    (package / "pyproject.toml").write_text(
        '[project]\nname = "example"\nversion = "1.0"\nrequires-python = ">=3.12"\n',
        encoding="utf-8",
    )
    implementation = package / "src/example.py"
    implementation.parent.mkdir()
    implementation.write_text("value = 1\n", encoding="utf-8")
    architecture = tmp_path / "tests/architecture/example/test_example_layout.py"
    architecture.parent.mkdir(parents=True)
    for file in (unit, architecture):
        file.write_text("def test_example():\n    assert actual == expected\n", encoding="utf-8")
    test_packages_have_collected_tests_and_metadata()
    architecture.write_text("def helper():\n    return 1\n", encoding="utf-8")
    message = ""
    try:
        test_packages_have_collected_tests_and_metadata()
    except AssertionError as error:
        message = str(error)
    assert "tests/architecture/example: テスト関数がありません" in message, (
        f"[workspace-package-needs-architecture-test] {message}"
    )
