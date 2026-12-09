"""ポータルの画面登録、認可定義、操作ガイドから画面仕様書を生成する。"""

import inspect
import sys
from collections import defaultdict
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from app.authorization.contract import bindings

from .frontend_reading import reading_guide
from .guide_operations import OPERATIONS
from .guide_scope import audit_rows
from .screen_links import screen_anchor, screen_role
from .screen_state import state_tables

ROOT = Path(__file__).resolve().parents[3]
FRONTEND = ROOT / "packages/frontend"
DOCUMENT = ROOT / "docs/generated/screens.md"


def source_link(obj, label):
    file = Path(inspect.getfile(obj)).relative_to(ROOT)
    anchor = "" if inspect.ismodule(obj) else f"#L{inspect.getsourcelines(obj)[1]}"
    return f"[{label}](../../{file.as_posix()}{anchor})"


def screen_roles():
    with frontend_registry() as registry:
        return {
            path: screen_role(path, s.purpose, s.description) for path, s in registry.screens().items()
        }


def screen_page(registry, groups, actions, guides, login_steps):
    routes = registry.screens()
    if routes.keys() != actions.keys():
        raise ValueError(f"画面登録と認可定義が一致しません: {sorted(routes.keys() ^ actions.keys())}")
    modules = {
        screen.path: module
        for name, module in sys.modules.copy().items()
        if name.startswith("pages.")
        for screen in getattr(module, "SCREENS", ())
    }
    examples = defaultdict(list)
    owners = {example: screen.path for screen in routes.values() for example in screen.examples}
    for guide in guides:
        for number, step in enumerate(guide.walkthrough, 1):
            owner = owners[step.example]
            definition = source_link(modules[owner], "画面定義")
            cases = []
            for node, articles in OPERATIONS.items():
                if number in articles.get(guide.id, ()):
                    filename, function = node.split("::")
                    cases.append(f"[`{function}`](../../tests/e2e/browser/{filename})")
            if not cases:
                raise ValueError(f"{guide.id} 手順{number}: 対応する業務試験がありません")
            examples[owner].append(
                f"- {step.instruction} {guide.title}・手順{number}（`#/guide/{guide.id}`） · {definition} · "
                + "、".join(cases)
            )

    tables = state_tables()
    lines = [
        "<!-- task docs:screens で生成 -->",
        "",
        "# 画面仕様書",
        "",
        f"ログイン後の{len(routes)}画面をナビゲーションの分類順に掲載します。"
        "URLの末尾の `…` には対象を指定するパスが続きます。"
        "操作例にはポータル内のガイドのパスと手順番号、画面定義へのリンクを示します。",
        "",
        *reading_guide(FRONTEND, source_link),
        "",
        "**起動・共通レイアウトの値**",
        "",
        *tables["共通"],
        "",
        "## ログイン",
        "",
        "未ログイン時はポータルの入口にログイン画面を表示します。社内アカウントでの認証手順は次のとおりです。",
        "",
        "| 状態 | 案内 | 操作 |",
        "| --- | --- | --- |",
        *(f"| {title} | {message} | {submit} |" for title, message, submit in login_steps.values()),
    ]
    lines.extend(["", "**ログイン画面の値**", "", *tables["ログイン"]])
    for group, label in groups.items():
        lines.extend(["", f"## {label}"])
        members = [s for s in routes.values() if modules[s.path].__package__ == f"pages.{group}"]
        for screen in sorted(
            members, key=lambda s: (s.parent or s.path, bool(s.parent), s.order, s.path)
        ):
            module = modules[screen.path]
            fixed = isinstance(screen.title, str)
            title = screen.title if fixed else (inspect.getdoc(module) or screen.path).rstrip("。")
            suffix = "…" if screen.path.endswith("/") else ""
            action = actions[screen.path]
            lines.extend(
                [
                    "",
                    f'<a name="{screen_anchor(screen.path)}"></a>',
                    "",
                    f"### {title}　`#/{screen.path}{suffix}`",
                    "",
                ]
            )
            if description := screen.description:
                lines.extend([description, ""])
            if not fixed:
                lines.append("- 表示時の見出し　" + source_link(screen.title, "見出しの決定処理"))
            if screen.primary_action:
                lines.append(f"- 主操作　{screen.primary_action}")
            if screen.group:
                menu = screen.menu_label or (screen.title if fixed else "表示時の見出し")
                if screen.menu_paths:
                    menu = source_link(screen.menu_paths, "閲覧者に応じて項目を生成")
                lines.append(f"- メニュー　{menu}")
            if screen.parent:
                lines.append(f"- 親画面　`#/{routes[screen.parent].path}`")
            lines.append(f"- 閲覧権限　[{action}](apis/authorization.md#{action})")
            lines.append(
                "- 実装　" + source_link(module, "画面定義") + " · " + source_link(screen.view, "描画")
            )
            if screen.load_data:
                lines.append(
                    "- 初期読込　"
                    + source_link(
                        screen.load_data, inspect.getdoc(screen.load_data) or screen.load_data.__name__
                    )
                )
            if screen.heading_action:
                lines.append(
                    "- 見出しの操作　"
                    + source_link(
                        screen.heading_action,
                        inspect.getdoc(screen.heading_action) or screen.heading_action.__name__,
                    )
                )
            lines.extend(["", "**入力・API応答から表示まで**", "", *tables[screen.path]])
            if steps := examples[screen.path]:
                lines.extend(["", "**関連する操作例**", "", *steps])
    lines.extend(
        [
            "",
            "## 受入条件別の操作ガイドと画面試験",
            "",
            "業務条件は記事から開ける操作説明に掲載します。試験の根拠が条件に直接ある場合と、要件単位の場合を区別しています。",
            "",
            "| 受入条件 | ガイド | 対応する業務画面試験 |",
            "| --- | --- | --- |",
        ]
    )
    for key, placement, cases in audit_rows(guides):
        evidence = "、".join(
            f"[`{case.split('::')[-1]}`](../../{case.split('::')[0]})" for case in cases
        )
        lines.append(f"| {key} | {placement} | {evidence or '直接の参照なし'} |")
    return "\n".join(lines) + "\n"


@contextmanager
def frontend_registry():
    js, http = ModuleType("js"), ModuleType("pyodide.http")
    js.__dict__.update(window=SimpleNamespace(portalSession={}), document=None)
    http.__dict__["pyfetch"] = None
    boundary = {"js": js, "pyodide": ModuleType("pyodide"), "pyodide.http": http}
    with (
        patch.dict(sys.modules, boundary),
        patch.object(sys, "path", [str(FRONTEND / "src/web_app"), *sys.path]),
    ):
        yield import_module("routing.screen_registry")


def render():
    with frontend_registry() as registry:
        return screen_page(
            registry,
            import_module("pages").GROUPS,
            bindings("screens"),
            import_module("content.guide_content").GUIDES,
            import_module("components.login_views").STEPS,
        )


if __name__ == "__main__":
    DOCUMENT.write_text(render(), encoding="utf-8", newline="\n")
