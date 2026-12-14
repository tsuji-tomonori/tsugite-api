"""ブラウザーの非同期処理と画面部品に適用する開発要件を検査する。"""

import ast
import re
import subprocess
from collections import Counter
from html.parser import HTMLParser

import tinycss2
from tinycss2.color4 import parse_color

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


def _check_public_javascript_pairs(tmp_path, rule, accepted, rejected, remedy, marker, lines=(1,)):
    """静的検査に追跡済みの合成ファイルを渡し、対象行と診断だけを照合する。"""
    script = ROOT / "tests/architecture/frontend/development_rules.cjs"
    path = "packages/frontend/public/fixture.js"
    file = tmp_path / path
    file.parent.mkdir(parents=True)
    file.write_text(accepted, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "--", path], cwd=tmp_path, check=True)
    for source, expected_lines in ((accepted, ()), (rejected, lines)):
        file.write_text(source, encoding="utf-8")
        status = subprocess.run(
            ["node", str(script), rule], cwd=tmp_path, capture_output=True, text=True, check=False
        )
        assert status.returncode == (1 if expected_lines else 0), f"[{marker}] {status.stderr or source}"
        for line in expected_lines:
            assert f"{path}:{line} {remedy}" in status.stderr, f"[{marker}] {status.stderr}"


def test_public_javascript_handles_aggregated_promises(tmp_path):
    """Promiseの集約結果を処理する場合は許可し、結果を破棄するanyとraceを拒否する。"""
    _check_public_javascript_pairs(
        tmp_path,
        "promise",
        "async function ready() { await Promise.any([Promise.resolve(1)]); }\n"
        "Promise.race([Promise.resolve(1)]).catch(() => 0);\n",
        "Promise.any([Promise.resolve(1)]);\nPromise.race([Promise.resolve(1)]);\n",
        "Promiseをawait、returnまたはcatchで処理してください",
        "public-js-promise-result",
        lines=(1, 2),
    )


def test_public_javascript_requires_listener_cleanup(tmp_path):
    """解除条件のある再登録と初回登録を許可し、条件のない関数内の再登録を拒否する。"""
    _check_public_javascript_pairs(
        tmp_path,
        "lifetime",
        'document.addEventListener("demo", work);\n'
        'function setup() { window.addEventListener("demo", work, {once: true}); }\n'
        'function attach(signal) { document.addEventListener("demo", work, {signal}); }\n',
        'function setup() { window.addEventListener("demo", work); }\n',
        "再登録されるリスナーにAbortSignalまたはonceを指定してください",
        "public-js-listener-cleanup",
    )


def test_public_javascript_only_allows_named_exports(tmp_path):
    """公開JavaScriptの名前付きエクスポートだけを受け付ける。"""
    _check_public_javascript_pairs(
        tmp_path,
        "export",
        "export const demo = 1;\n",
        "export default 1;\n",
        "名前付きエクスポートを使用してください",
        "public-js-named-exports",
    )


def test_public_javascript_rejects_only_type_directive_comments(tmp_path):
    """型抑止の語を説明する文字列は許可し、実際のコメント指示を拒否する。"""
    _check_public_javascript_pairs(
        tmp_path,
        "ignore",
        'const description = "@ts-ignore";\n',
        "const value = 1;\n// @ts-ignore\nconst answer = value;\n",
        "型の不一致を修正してください",
        "public-js-type-directive",
        lines=(2,),
    )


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


def fixed_feature_css_value(property_name, token):
    """共通トークンを経由しない色や寸法を識別する。"""
    return (
        token.type in {"dimension", "hash"}
        or token.type == "number"
        and token.value != 0
        or token.type == "function"
        and token.lower_name not in {"var", "url"}
        or property_name in {"color", "background", "background-color", "outline", "outline-color"}
        and token.type == "ident"
        and token.lower_value not in {"transparent", "currentcolor"}
        and parse_color(token) is not None
    )


def feature_css_violations(root):
    """画面固有のCSSを読み、直接値を指定したファイルと行を返す。"""
    bad = []
    for p in project_files(root / PAGES, ".css"):
        for d in declarations(tinycss2.parse_stylesheet(p.read_text())):
            if d.lower_name.startswith(
                ("color", "background", "margin", "padding", "gap", "font", "outline")
            ):
                if any(fixed_feature_css_value(d.lower_name, t) for t in d.value):
                    bad.append((p, d.source_line))
    return bad


def test_feature_design_tokens():
    """画面固有のCSSで配色・余白・文字サイズを指定するときは共通トークンを使う。"""
    require_clean(feature_css_violations(ROOT), "ui.cssの共通トークンを参照してください")


def test_feature_css_requires_tokens_for_named_colors(tmp_path):
    """透明・共通参照を受け入れ、配色・外枠の色や寸法の直書きを拒否する。"""
    path = tmp_path / PAGES / "fixture.css"
    path.parent.mkdir(parents=True)
    path.write_text(
        ".fixture { COLOR: currentColor; background: transparent; }\n"
        ".panel { color: var(--ink); background-color: inherit; margin: 0; }\n"
        ".guide { outline: var(--guide-mark-stroke) solid var(--guide-mark-color);"
        " outline-color: currentColor; outline-offset: var(--guide-mark-gap); }\n",
        encoding="utf-8",
    )
    assert not feature_css_violations(tmp_path)
    path.write_text(
        ".fixture {\n  COLOR: red;\n  background: rebeccapurple;\n"
        "  outline: var(--guide-mark-stroke) solid red;\n"
        "  outline-color: rgb(214, 50, 50);\n"
        "  outline-offset: 2px;\n}\n",
        encoding="utf-8",
    )
    assert feature_css_violations(tmp_path) == [(path, i) for i in range(2, 7)], (
        "[feature-css-named-color-token]"
    )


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
