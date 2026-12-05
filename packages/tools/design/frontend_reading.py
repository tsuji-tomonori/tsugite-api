"""配信HTMLとビルド定義から、フロントエンドの起点とソースの読み順を生成する。"""

from html.parser import HTMLParser
from importlib import import_module
from pathlib import Path

import yaml

from packages.tools.packaging import build_frontend


class EntryScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = {}

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "script" and "src" in fields:
            self.scripts[fields.get("type")] = fields


def reading_guide(frontend, source_link):
    portal_navigation = import_module("routing.portal_navigation")
    portal_shell = import_module("runtime.portal_shell")
    portal_ui = import_module("runtime.portal_ui")

    root = build_frontend.ROOT
    html = frontend / "public/index.html"
    scripts = EntryScripts()
    scripts.feed(html.read_text(encoding="utf-8"))
    entry = scripts.scripts["py"]
    source = frontend / "src/web_app" / entry["src"].lstrip("/")
    if not source.is_file():
        raise ValueError(f"Pythonの起動ファイルがありません: {source}")
    workflow = root / ".github/workflows/main-quality.yml"
    jobs = yaml.safe_load(workflow.read_text())["jobs"]
    builder = Path(build_frontend.__file__).relative_to(root).as_posix()
    command = next(
        step["run"].strip()
        for job in jobs.values()
        for step in job["steps"]
        if builder in step.get("run", "")
    )
    return [
        "## フロントエンドのソースの読み方",
        "",
        f"1. [配信HTML](../../{html.relative_to(root)}) が "
        f"`{scripts.scripts['module']['src']}` を読み込み、"
        f"`{entry['config']}` を使って [Pythonの入口](../../{source.relative_to(root)})"
        f"（配信時は `{entry['src']}`）を起動します。入口はファイル末尾から読みます。",
        "2. "
        + source_link(portal_ui.render, "初回描画")
        + "でアプリをマウントし、起動処理が設定と利用者を復元します。"
        + source_link(portal_shell.Portal.populate, "共通レイアウト")
        + "が画面の描画関数を呼びます。",
        "3. 各画面の「画面定義」で描画関数と初期読込関数を確認します。"
        + source_link(portal_navigation.load, "URLに応じた読込")
        + "から初期値を、描画部品のフォームやボタンから"
        + source_link(portal_ui.run, "操作完了時の再描画")
        + "をたどれます。",
        "",
        f"ビルドは [CI設定](../../{workflow.relative_to(root)}) の `{command}` です。"
        + source_link(build_frontend.build, "ビルド処理")
        + "が公開ファイル、Pythonソース、CSSとブラウザ用Python実行環境を "
        + f"`{build_frontend.DIST.relative_to(root)}` に集めます。",
        "",
        "各画面の表は入力欄ID・URL・APIクライアントの応答・その他の代入式から、"
        "ブラウザの共有辞書 `ctx` のキーと、その値を描く部品へ順に読めます。入れ子の更新は最上位のキーにまとめます。"
        "「代入」と部品名から根拠の行を開けます。APIのHTTPメソッドとパスは"
        "[画面とAPIの対応表](apis/screen-usage.md)を参照してください。",
        "",
        "画面の登録、初期読込、イベントから静的にたどれる候補を掲載しています。"
        "権限や入力によって実行経路は変わります。「描画処理で参照」は表示条件などの読み取り、"
        "「未特定」は静的に結び付けられなかった箇所です。入力を直接APIに送るだけの操作には `ctx` の行はありません。",
    ]
