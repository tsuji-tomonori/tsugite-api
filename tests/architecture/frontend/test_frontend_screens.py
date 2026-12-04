"""全画面で機能ごとの定義を検査し、共通コードへの画面登録と個別画面間の直接依存を検出する。"""

import ast
from pathlib import Path

import tinycss2

from packages.frontend.src.web_app.pages import GROUPS

from ..core.case_text import KANA
from ..core.project import ROOT, project_files
from .frontend_screens import screen_violations


def test_portal_screens_keep_their_feature_boundaries():
    """全画面で機能ごとの定義を検査し、共通コードへの画面登録と個別画面間の直接依存を検出する。"""
    root = ROOT / "packages/frontend/src/web_app"

    errors = []
    for layer in (root / "pages", ROOT / "packages/backend/src/app/apis"):
        sources = [
            path.relative_to(layer) for path in layer.rglob("*.py") if path != layer / "__init__.py"
        ]
        assert {path.parts[0] for path in sources} == set(GROUPS)
        assert all(len(path.parts) == 2 for path in sources)
    assert all((root / "pages" / group / "__init__.py").is_file() for group in GROUPS)
    for path in project_files(root, ".py"):
        errors.extend(screen_violations(path.relative_to(root), path.read_text(encoding="utf-8")))
    assert not errors, "\n".join(errors)


def test_feature_can_compose_components():
    """分類配下の画面が共通の表示部品を組み合わせられる。"""
    source = (
        "from components.reports import view\n"
        "from runtime.portal_ui import ctx\n"
        "from routing.screen_registry import Screen as Page\n"
        "SCREENS = (Page('reports', '一覧', view),)\n"
    )
    assert screen_violations(Path("pages/organization/reports.py"), source) == []


def test_feature_requires_local_screen_declaration():
    """画面定義の欠落、空の宣言、別モジュールからの丸ごと転送を検出する。"""
    path = Path("pages/organization/reports.py")
    for source in (
        "def view(): pass",
        "SCREENS = ()",
        "SCREENS = other.SCREENS",
        "SCREENS = (first, second)",
    ):
        assert any("SCREENS" in error for error in screen_violations(path, source)), source


def test_shared_code_cannot_own_or_import_an_individual_screen():
    """共通コードに移した画面一覧と、別名で取り込んだ個別画面の両方を検出する。"""
    errors = screen_violations(
        Path("routing/screen_registry.py"), "from pages import reports as r\nSCREENS = (r.page,)"
    )
    assert any(":1:" in error and "直接参照" in error for error in errors)
    assert any(":2:" in error and "SCREENS" in error for error in errors)


def test_feature_cannot_depend_on_another_screen_or_the_shell():
    """画面間の相対インポートと共通レイアウトへの逆向き依存を行番号付きで検出する。"""
    errors = screen_violations(
        Path("pages/organization/orders.py"),
        "from .reports import view\nfrom runtime import portal_shell\nSCREENS = (screen,)\n",
    )
    assert any(":1:" in error and "pages.organization.reports" in error for error in errors)
    assert any(":2:" in error and "portal_shell" in error for error in errors)


def test_shared_layout_delegates_route_dispatch():
    """共通レイアウトへのURL別の条件分岐を検出し、通知やガイドへのリンクを許可する。"""
    path = Path("runtime/portal_shell.py")
    assert screen_violations(path, "button(go, 'notifications')") == []
    setup = (
        "from runtime.portal_ui import route as current_route\nuser, page = ctx['me'], current_route()\n"
    )
    for source in (
        "if page == 'orders': orders()",
        "view() if route().startswith('orders/') else fallback()",
        "match page:\n    case 'orders': orders()",
    ):
        assert any("振り分け" in error for error in screen_violations(path, setup + source)), source


def test_page_loading_stays_in_the_feature():
    """遷移時の状態破棄を許可し、共通ナビゲーションに戻した画面別API取得を検出する。"""
    path = Path("routing/portal_navigation.py")
    setup = "async def load():\n    page = route()\n"
    cleanup = "    if page != 'keys': ctx.pop('issued_key', None)\n"
    assert screen_violations(path, setup + cleanup) == []
    branch = "    if page == 'orders': await client.api('/orders')\n"
    assert any("load_data" in error for error in screen_violations(path, setup + branch))


def test_components_cannot_import_pages_and_pages_cannot_define_widgets() -> None:
    """部品からの画面参照とページ内の独自描画を別名・相対インポートでも検出する。"""
    for source in ("import pages", "from pages.orders import view as draw", "from .. import pages"):
        assert screen_violations(Path("components/panel.py"), source)
    for source in ("from puepy import t as ui", "from js import document as dom", "import puepy.core"):
        errors = screen_violations(Path("pages/orders/fields.py"), source)
        assert any("描画とDOM操作" in error for error in errors)
    errors = screen_violations(Path("components/request.py"), "from pyodide.http import pyfetch")
    assert any("HTTP通信" in error for error in errors)


def test_frontend_source_describes_files_and_public_functions() -> None:
    """フロントのソース先頭行と公開関数の説明が日本語で記述されていることを確認する。"""
    frontend = ROOT / "packages/frontend"
    errors = []
    for folder in ("src", "tests", "typings", "public"):
        for suffix in (".py", ".css", ".html", ".svg"):
            for path in project_files(frontend / folder, suffix):
                errors.extend(description_errors(path, path.read_text(encoding="utf-8")))
    assert not errors, "\n".join(errors)


def test_markup_and_styles_require_a_japanese_comment() -> None:
    """スタイルとマークアップは、各形式のコメントで先頭に日本語の説明を書く。"""
    assert description_errors(Path("style.css"), "/* search */ .item { color: red; }")
    assert not description_errors(Path("style.css"), "/* 検索欄の外観を定める。 */")
    assert not description_errors(Path("index.html"), "<!-- 検索画面を表示する。 -->")


def description_errors(path: Path, source: str) -> list[str]:
    errors = []
    if path.suffix in {".css", ".html", ".svg"}:
        first = source.partition("\n")[0]
        opening, closing = ("/*", "*/") if path.suffix == ".css" else ("<!--", "-->")
        if not (first.startswith(opening) and first.endswith(closing) and KANA.search(first)):
            errors.append(f"{path}: 先頭行に日本語の説明コメントが必要です")
    if path.suffix == ".py" and "src" in path.parts:
        for node in ast.parse(source).body:
            functions = node.body if isinstance(node, ast.ClassDef) else [node]
            for function in functions:
                if isinstance(
                    function, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and not function.name.startswith("_"):
                    if not KANA.search(ast.get_docstring(function) or ""):
                        errors.append(
                            f"{path}:{function.lineno}: 公開関数の責務を日本語で記載してください"
                        )
    return errors


def test_all_screen_layouts_measure_spacing_before_and_after_expansion():
    """全画面の巡回が、折りたたみの展開前後に操作と表の余白を実測することを保証する。"""
    source = ast.parse((ROOT / "tests/e2e/browser/test_layout.py").read_text())
    functions = {f.name: f for f in source.body if isinstance(f, ast.FunctionDef)}

    def calls(name):
        return [ast.unparse(node) for node in ast.walk(functions[name]) if isinstance(node, ast.Call)]

    assert "inspect_screen(page, request.node, role, label)" in calls("test_role_screen_layout")
    assert "assert_layout(page)" in calls("inspect_screen")
    steps = [ast.unparse(step) for step in functions["assert_layout"].body]
    expand = next(i for i, step in enumerate(steps) if "node.open = true" in step)
    assert "assert_action_spacing(page)" in steps[:expand]
    assert "assert_action_spacing(page)" in steps[expand + 1 :]
    assert "assert_action_spacing(page)" in calls("test_table_action_clearance")


def test_task_cards_use_shared_history_action():
    """一覧にある全タスクカードが、表示位置を記憶する共通の詳細操作を経由する。"""
    root = ROOT / "packages/frontend/src/web_app"
    cards = []
    for path in project_files(root, ".py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.Call):
                continue
            attrs = {kw.arg: kw.value for kw in node.keywords}
            classes = attrs.get("classes")
            if isinstance(classes, ast.Constant) and "task-ticket" in str(classes.value).split():
                cards.append((path, attrs))
    assert cards
    for path, attrs in cards:
        handler = attrs.get("on_click")
        assert isinstance(handler, ast.Call) and ast.unparse(handler.func) == "action", path
        assert [ast.unparse(arg) for arg in handler.args[:2]] == ["open_ticket", "key"], path
        assert ast.unparse(attrs["id"]) == "'ticket-' + key", path


def test_table_containers_provide_shared_block_spacing():
    """共通の一覧表とスクロール表の上下に、通常のスタイルで最低8pxを確保する。"""
    sheet = ROOT / "packages/frontend/src/web_app/components/list_layout.css"
    margins = {}
    for rule in tinycss2.parse_stylesheet(sheet.read_text(), skip_comments=True, skip_whitespace=True):
        if rule.type != "qualified-rule":
            continue
        selectors = {s.strip() for s in tinycss2.serialize(rule.prelude).split(",")}
        for declaration in tinycss2.parse_declaration_list(rule.content):
            if declaration.type != "declaration" or declaration.lower_name != "margin-block":
                continue
            values = [v for v in declaration.value if v.type != "whitespace"]
            for selector in selectors & {".resource-table", ".table-scroll"}:
                assert 1 <= len(values) <= 2
                assert all(v.type == "dimension" and v.lower_unit == "px" for v in values)
                margins[selector] = min(v.value for v in values)
    assert set(margins) == {".resource-table", ".table-scroll"}
    assert min(margins.values()) >= 8, margins


def test_portal_buttons_declare_their_intent():
    """共通ボタンの配色を直書きした画面や、画面移動に実行用の配色を割り当てた箇所を検出する。"""
    root = ROOT / "packages/frontend/src/web_app"
    errors = []
    for path in project_files(root, ".py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if (
                    "btn" in node.value.split()
                    and path.relative_to(root).as_posix() != "content/button_style.py"
                ):
                    errors.append(f"{path}:{node.lineno} ボタンの配色は共通関数で指定してください")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "btn":
                intent = next((k.value for k in node.keywords if k.arg == "intent"), None)
                navigate = (
                    len(node.args) > 1 and isinstance(node.args[1], ast.Name) and node.args[1].id == "go"
                )
                if intent is None or (
                    navigate and not (isinstance(intent, ast.Constant) and intent.value == "view")
                ):
                    errors.append(f"{path}:{node.lineno} 操作に対応する役割を指定してください")
    assert not errors, "\n".join(errors)
