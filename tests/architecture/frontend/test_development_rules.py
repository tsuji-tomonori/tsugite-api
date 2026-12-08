"""ブラウザーの非同期処理と画面部品に適用する開発要件を検査する。"""

import ast
import re
import subprocess
from collections import Counter
from html.parser import HTMLParser

import tinycss2

from ..core.project import ROOT, project_files
from ..core.rule_sources import calls, modules, require_clean

FRONT = ROOT / "packages/frontend"
PAGES = "packages/frontend/src/web_app/pages"


def javascript(rule):
    subprocess.run(
        ["node", str(ROOT / "tests/architecture/frontend/development_rules.cjs"), rule],
        cwd=ROOT,
        check=True,
    )


def test_bounded_promises():
    """公開スクリプトのPromise一括実行を最大16件に制限する。"""
    javascript("concurrency")


def test_html_insertion():
    """画面にはHTML文字列を直接挿入せず、安全なDOM操作を使う。"""
    javascript("html")
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules("packages/frontend/src").items()
            for n in ast.walk(t)
            if isinstance(n, ast.Attribute)
            and (
                n.attr == "insertAdjacentHTML"
                or isinstance(n.ctx, ast.Store)
                and n.attr in {"innerHTML", "outerHTML"}
            )
        ),
        "textContentで表示してください",
    )


def test_javascript_evaluation():
    """ブラウザーで文字列をスクリプトとして動的に実行しない。"""
    javascript("eval")


def test_handled_promises():
    """公開スクリプトで生成したPromiseを未処理の式として破棄しない。"""
    javascript("promise")


def test_listener_lifetime():
    """再実行される関数で登録する文書・ウィンドウのリスナーには解除条件を設ける。"""
    javascript("lifetime")


def test_named_exports():
    """公開スクリプトが機能をエクスポートするときは名前を付ける。"""
    javascript("export")


def test_type_suppression():
    """ブラウザースクリプトでts-ignoreによる型エラーの抑止を使用しない。"""
    javascript("ignore")


def test_no_arbitrary_utilities():
    """画面コードのCSSクラスにTailwindの任意値ユーティリティを埋め込まない。"""
    pattern = re.compile(r"(?:^|\s)(?:[\w-]+:)*[\w-]+-\[[^\]]+\]")
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules("packages/frontend/src").items()
            for n in ast.walk(t)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and pattern.search(n.value)
        ),
        "デザインシステムのクラスを使用してください",
    )


def declarations(rules):
    for rule in rules:
        if rule.type == "qualified-rule":
            yield from (
                d for d in tinycss2.parse_declaration_list(rule.content) if d.type == "declaration"
            )
        elif rule.type == "at-rule" and rule.content:
            yield from declarations(tinycss2.parse_rule_list(rule.content))


def test_feature_design_tokens():
    """画面固有のCSSで配色・余白・文字サイズを指定するときは共通トークンを使う。"""
    bad = []
    for p in project_files(ROOT / PAGES, ".css"):
        for d in declarations(tinycss2.parse_stylesheet(p.read_text())):
            if d.name.startswith(("color", "background", "margin", "padding", "gap", "font")):
                if any(
                    t.type in {"dimension", "hash"}
                    or t.type == "number"
                    and t.value != 0
                    or t.type == "function"
                    and t.lower_name not in {"var", "url"}
                    for t in d.value
                ):
                    bad.append((p, d.source_line))
    require_clean(bad, "ui.cssの共通トークンを参照してください")


def test_feature_buttons():
    """個別画面は素のボタンを生成せず、共通の操作部品を使用する。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules(PAGES).items()
            for name, n in calls(t)
            if name.endswith(".button")
        ),
        "画面から共通のボタン部品を呼んでください",
    )


def test_stacking_tokens():
    """ポータルの重なり順は共通トークンで指定する。"""
    for base in (FRONT / "public", FRONT / "src"):
        for p in project_files(base, ".css"):
            for d in declarations(tinycss2.parse_stylesheet(p.read_text())):
                if d.name == "z-index":
                    assert tinycss2.serialize(d.value).strip().startswith("var("), (
                        f"{p}:{d.source_line}: z-indexに共通トークンを使用してください"
                    )


class SvgPaths(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        if tag == "path" and (data := dict(attrs).get("d")):
            self.paths.append(" ".join(data.split()))


def test_unique_inline_icons():
    """画面のHTMLとPythonテンプレート内に同じSVGパスを重複して埋め込まない。"""
    icons = SvgPaths()
    for p in project_files(FRONT / "public", ".html"):
        icons.feed(p.read_text())
    for t in modules("packages/frontend/src").values():
        for n in ast.walk(t):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and "<svg" in n.value:
                icons.feed(n.value)
    assert not [d for d, count in Counter(icons.paths).items() if count > 1], (
        "同じアイコンを共有資材へ移してください"
    )


def test_button_labels():
    """共通の操作ボタンに空の表示名を指定しない。"""
    require_clean(
        (
            (p, n.lineno)
            for p, t in modules("packages/frontend/src").items()
            for name, n in calls(t)
            if name.split(".")[-1] in {"button", "btn"}
            and n.args
            and isinstance(n.args[0], ast.Constant)
            and not str(n.args[0].value or "").strip()
            and not any(k.arg in {"aria_label", "aria_labelledby"} for k in n.keywords)
        ),
        "操作内容を示す表示名またはアクセシブル名を指定してください",
    )
