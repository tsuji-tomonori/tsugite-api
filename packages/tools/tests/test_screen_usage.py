"""画面固有の経路、権限、手動リクエストの到達条件を検証する。"""

import ast

from packages.tools.design.effects import SourceIndex
from packages.tools.design.generate import catalog
from packages.tools.design.manual_usage import ORIGIN, required_prefix
from packages.tools.design.screen_usage import ScreenCalls, screen_usage
from packages.tools.design.workspace_usage import ADMIN, LEAD, ROLES


def test_workspace_actions_and_manual_destinations():
    """部署・プロジェクトの各画面で許可される操作と手動送信の条件を実装から区別する。"""
    _, routes = catalog(True)
    _, calls, dynamic, index, roles = screen_usage(routes)
    load = ("/api/workspace", "GET")
    unit = "/api/workspace/units/{key}"
    save = (unit, "PUT")
    usage = (unit + "/usage", "GET")
    metrics = ("/api/metrics", "GET")
    summaries = ("/api/workspace/unit-summaries", "GET")
    preview = (unit + "/lifecycle-preview", "GET")
    count = ("/api/dashboard/active-entitlements", "GET")
    for root in ("departments", "projects"):
        assert calls[root] == ({load, summaries, count} if root == "projects" else {load, summaries})
        assert roles[root, summaries] == {ADMIN}
        if root == "projects":
            assert roles[root, count] == set(ROLES)
        for page in (root + "/create", root + "/edit/"):
            assert calls[page] == {load, save}
            assert roles[page, save] == {ADMIN}
        monitor = root + "/monitor/"
        assert calls[monitor] == ({load, usage, metrics} if root == "departments" else {load, usage})
        assert roles[monitor, usage] == {ADMIN, LEAD}
        if root == "departments":
            assert roles[monitor, metrics] == {LEAD}
        member = root + "/member/"
        assert calls[member] == {load, ("/api/members", "GET"), ("/api/workspace/memberships", "PUT")}
        detail = root + "/"
        assert roles[detail, summaries] == {ADMIN}  # 同じ接頭辞のページ送り
        assert (count in calls[detail]) == (root == "projects")
        if root == "projects":
            assert roles[detail, count] == set(ROLES)
        for op in (
            preview,
            (unit, "DELETE"),
            (unit + "/transfer", "POST"),
            ("/api/workspace/memberships", "DELETE"),
        ):
            assert roles[detail, op] == {ADMIN}
        assert roles[detail, (unit + "/state", "PUT")] == {ADMIN, LEAD}
    assert not {usage, summaries, preview, count} & calls["attributes/"]
    assert calls["workspace"] == {load, summaries}
    assert roles["workspace", summaries] == {ADMIN}
    assert all(metrics not in calls[name] for name in ("departments", "departments/", "workspace"))
    assert ("/api/requests", "GET") in calls["catalog"] - calls["inventory"]
    assert ("/api/credentials", "POST") in calls["console"] & calls["api/"]
    assert ("/api/task-assignment", "PUT") in calls["tasks"] & calls["tasks/"]
    publication_decision = ("/api/apis/{key}/publication-decisions", "POST")
    assert publication_decision in calls["tasks/"]
    assert publication_decision not in calls["inbox"] | calls["mine"]
    for use_decision in (
        ("/api/requests/{key}/{project}/{environment}", "POST"),
        ("/api/requests/{key}/{project}/{environment}/{principal}", "POST"),
    ):
        assert use_decision in calls["inbox"] & calls["mine"]
    manual = {
        (kind, detail): pages
        for (scope, _, kind, detail), pages in dynamic.items()
        if scope == "components.manual_request.send"
    }
    assert {kind for kind, _ in manual} == {"条件付き経路", "利用者指定の任意URL"}
    assert all(pages == {"console", "console/"} for pages in manual.values())
    assert any(kind == "条件付き経路" and "`/api/invoke/`" in detail for kind, detail in manual)
    manual_only = ScreenCalls(index, {("/api/invoke/future", "GET")}, "console")
    manual_only.follow("components.manual_request.send")
    assert not manual_only.calls


def test_only_registered_callback_keeps_captured_arguments(tmp_path):
    """共有部品が登録したハンドラーだけに呼び出し元の引数とクロージャーを引き継ぐ。"""
    source = tmp_path / "example.py"
    source.write_text(
        "from apis.client import api\nfrom runtime.portal_ui import action\n"
        "def shared(handler, unused):\n    action(handler)\n"
        "def page(path):\n"
        '    def save():\n        api(path, "PUT")\n'
        '    def remove():\n        api(path, "DELETE")\n'
        "    shared(save, remove)\n"
    )
    scan = ScreenCalls(
        SourceIndex([tmp_path]), {("/api/item", "PUT"), ("/api/item", "DELETE")}, "example"
    )
    scan.follow("example.page", [{"/item"}])
    assert scan.calls == {("/api/item", "PUT")}
    assert not scan.unknown


def test_manual_prefix_requires_unconditional_rejection():
    """同一オリジンとの前方一致が正常復帰の必要条件である場合だけ経路を限定する。"""

    def prefix(body):
        fn = ast.parse("def guard(url, origin):\n" + body).body[0]
        return required_prefix(fn, {"origin": ORIGIN})

    condition = 'not url.startswith(origin + "/api/invoke/")'
    assert prefix(f"    if {condition} or invalid:\n        raise ValueError()") == "/api/invoke/"
    assert prefix(f"    if {condition} and invalid:\n        raise ValueError()") is None
    assert prefix(f"    if {condition}:\n        return") is None
    assert (
        prefix(f"    if skip:\n        return\n    if {condition}:\n        raise ValueError()") is None
    )
    assert prefix('    if not url.startswith("/api/"):\n        raise ValueError()') is None
