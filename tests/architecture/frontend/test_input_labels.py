"""全入力のモデル登録と必須判定の伝播、形式検証ジョブでのテスト実行を検査する。"""

import ast
import json

import pytest
import yaml

from tests.formal.input_labels import EDITORS, check_report

from ..core.project import ROOT, project_files

FRONTEND = ROOT / "packages/frontend/src/web_app"
CASES = ROOT / "tests/formal/input_labels.json"
ADAPTERS = {
    ("controls", "field"),
    ("console", "select"),
    ("credential_views", "number"),
    ("credential_views", "choose"),
    ("login_views", "auth_input"),
    ("api_docs", "option_list"),
    ("review_flow", "menu"),
}


def check_inputs(path, source, cases):
    tree = ast.parse(source)
    parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    errors, used = [], set()
    aliases = {
        a.asname or a.name: a.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        for a in node.names
    }
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        function = ast.unparse(node.func).split(".")
        tag = aliases.get(function[-1], function[-1])
        native = tag in {"input", "textarea", "select"} and (
            len(function) > 1 and aliases.get(function[-2], function[-2]) == "t"
        )
        outer = node
        scope = []
        while outer in parents:
            outer = parents[outer]
            scope.append(outer)
        definition = next((n for n in scope if isinstance(n, ast.FunctionDef)), None)
        owner = definition.name if definition else ""
        if tag == "legend":
            for call in ast.walk(node):
                if isinstance(call, ast.Call) and ast.unparse(call.func) == "input_rule":
                    key = call.args[0]
                    if isinstance(key, ast.Constant) and key.value in cases:
                        used.add(key.value)
                    else:
                        errors.append(f"{node.lineno}: 必須グループに入力モデルの対応がありません")
            continue
        if not native and (
            tag not in {name for _, name in ADAPTERS}
            or tag == "field"
            and not node.args
            or tag == "menu"
            and path.stem != "review_flow"
        ):
            continue
        kw = {k.arg: k.value for k in node.keywords}
        required = kw.get("required")
        key = None
        if (
            native
            and isinstance(required, ast.Name)
            and required.id == "required"
            and (path.stem, owner) == ("api_docs", "input_param")
        ):
            required = next(
                (
                    n.value
                    for n in ast.walk(definition)
                    if isinstance(n, ast.Assign)
                    and n.lineno < node.lineno
                    and any(ast.unparse(t) == "required" for t in n.targets)
                    and isinstance(n.value, ast.Call)
                    and ast.unparse(n.value.func) == "input_rule"
                ),
                None,
            )
        if native and (path.stem, owner) in ADAPTERS:
            binding = ast.unparse(required) if required else ""
            if binding not in {"required", "bool(required)"}:
                errors.append(f"{node.lineno}: 共通部品が必須判定を入力へ渡していません")
        else:
            if isinstance(required, ast.Call) and ast.unparse(required.func) == "input_rule":
                key = required.args[0]
            elif tag == "field" and required is None:
                key = kw.get("rule", node.args[1])
            if not isinstance(key, ast.Constant) or key.value not in cases:
                errors.append(f"{node.lineno}: {tag} に入力モデルの対応がありません")
                continue
            used.add(key.value)
            identifier = (
                kw.get("id")
                if native
                else node.args[1]
                if len(node.args) > 1 and tag != "menu"
                else None
            )
            if isinstance(identifier, ast.Constant) and identifier.value != key.value:
                errors.append(f"{node.lineno}: {identifier.value} の入力モデルが一致しません")
        if native and (key is None or any(cases[key.value])):
            label = next(
                (
                    n
                    for n in scope
                    if isinstance(n, ast.With)
                    and any(
                        isinstance(i.context_expr, ast.Call)
                        and ast.unparse(i.context_expr.func).endswith(".label")
                        for i in n.items
                    )
                ),
                None,
            )
            if label is None or not any(
                isinstance(n, ast.Expr)
                and isinstance(n.value, ast.Call)
                and ast.unparse(n.value.func).endswith(".span")
                for n in label.body
            ):
                errors.append(f"{node.lineno}: 必須記号を表示するラベルの見出しがありません")
    return used, errors


def test_inputs_have_model_cases():
    """画面を横断して全入力と形式モデルを双方向に照合し、登録や必須判定の伝播漏れを検出する。"""
    cases = json.loads(CASES.read_text())
    used, errors = set(), []
    for path in project_files(FRONTEND, ".py"):
        keys, problems = check_inputs(path, path.read_text(), cases)
        used.update(keys)
        errors.extend(f"{path.name}:{msg}" for msg in problems)
    assert not errors, "\n".join(errors)
    assert used == set(cases)


def test_input_case_execution_is_required():
    """全項目の再生成とテスト実行結果の照合が必須の形式検査に含まれることを確認する。"""
    script = (ROOT / "tests/formal/check.sh").read_text().splitlines()
    assert 'python3 tests/formal/input_labels.py --quint "$quint"' in script
    assert any(
        "tests/architecture/frontend/test_input_labels.py" in line
        and "packages/frontend/tests/test_input_labels.py" in line
        and '--junitxml="$out/input-labels.xml"' in line
        for line in script
    )
    assert 'python3 tests/formal/input_labels.py --report "$out/input-labels.xml"' in script

    workflow = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text())
    job = workflow["jobs"]["test"]
    assert "browser" in job["needs"]
    steps = job["steps"]
    merge = next(
        i for i, step in enumerate(steps) if "ci_browser_shards --count 2 --merge" in step.get("run", "")
    )
    labels = next(
        i
        for i, step in enumerate(steps)
        if step.get("run")
        == "python3 tests/formal/input_labels.py --browser-report artifacts/tests-e2e-browser.xml"
    )
    assert merge < labels
    assert steps[merge]["if"] == steps[labels]["if"] == "needs.browser.result == 'success'"
    assert not steps[labels].get("continue-on-error", False)


def test_skipped_editor_evidence_fails(tmp_path):
    """対象の編集画面または配色検査がスキップされた実行記録ではCIを通さない。"""
    report = tmp_path / "result.xml"
    report.write_text(
        '<testsuite><testcase name="test_required_label_colors"><skipped/></testcase><testcase name="test_save_public_destination"/></testsuite>'
    )
    with pytest.raises(SystemExit, match="test_required_label_colors"):
        check_report(report, browser=True)
    with pytest.raises(SystemExit, match=r"test_editor_required_labels\[edit/stock\]"):
        check_report(report)


def test_input_model_rejects_bypasses():
    """新規項目の未登録、他項目の流用、固定値による上書き、見出し欠落を拒否する。"""
    cases = {"name": [False] * 4, "reason": [True] * 4}
    for source in (
        'field("新規", "new")',
        'field("新規", "new", required=input_rule("name"))',
        'field("理由", "reason", required=False)',
        'from puepy import t as ui\nui.textarea(id="reason", required=input_rule("reason"))',
        'with t.label():\n    t.select(id="reason", required=input_rule("reason"))',
    ):
        assert check_inputs(FRONTEND / "components/example.py", source, cases)[1], source


def test_listing_required_fields_match_save_contract():
    """保存APIの必須項目が増えたときは自動補完・固定値・画面入力の対応を見直す。"""
    cases = json.loads(CASES.read_text())
    from app.schemas.catalog.registration import NewListing, Register

    for schema, creating in ((NewListing, True), (Register, False)):
        required = {key for key, field in schema.model_fields.items() if field.is_required()}
        # 説明は定義から補完し、編集時の提供プロジェクトは既存商品の値を使う。
        direct = {"name": "name", "spec": "spec", "targets": "listing-targets"}
        assert required == set(direct) | {"owner", "summary"} | ({"slug"} if creating else set())
        for key in (*direct.values(), "listing-owner"):
            assert all(cases[key]), key
        assert cases["api-slug"][int(creating)] == creating


def test_edit_routes_have_rendered_cases():
    """編集・所属・プロフィールの登録ルートと包括ルートに実画面の照合ケースを必須とする。"""
    routes = {
        node.args[0].value
        for path in (FRONTEND / "pages").glob("*/__init__.py")
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.Call)
        and ast.unparse(node.func) == "Screen"
        and isinstance(node.args[0], ast.Constant)
    }
    editors = {
        route for route in routes if {"edit", "member"} & set(route.split("/")) or "profile" in route
    }
    editors.update({"register", "metadata/", "attributes/"})
    covered = {
        max((r for r in routes if r == path or r.endswith("/") and path.startswith(r)), key=len)
        for path in EDITORS
    }
    assert editors == covered
