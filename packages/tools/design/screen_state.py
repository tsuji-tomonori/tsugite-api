"""画面から到達する処理をたどり、入力・API応答・画面状態・描画の対応を求める。"""

import ast
from collections import defaultdict

from .effects import SourceIndex, literal
from .screen_usage import NAVIGATION, UNKNOWN, WEB, ScreenCalls, registered_calls

# 通常の文字列や画面パスの確定値と区別し、既存の条件判定では未知として扱う。
STATE = UNKNOWN + "辞書"
REF = UNKNOWN + "別名 "
KEY = UNKNOWN + "状態 "
API = UNKNOWN + "応答 "
INPUT = UNKNOWN + "入力 "
URL = UNKNOWN + "URL "
ORIGINS = (KEY, API, INPUT, URL)


def field_values(values, field):
    fields: set[str] = set()
    for source in values:
        if source == STATE:
            key = field if isinstance(field, str) else "〈動的キー〉"
            fields.update((KEY + key, REF + key))
        elif source.startswith(REF):
            fields.add(source)
        elif source.startswith(ORIGINS):
            if isinstance(field, str) and (source.endswith("()") or source == URL + "location.hash"):
                source += "." + field
            fields.add(source)
    return fields


class StateCalls(ScreenCalls):
    def __init__(self, index, routes, page, role=None, root=WEB):
        super().__init__(index, routes, page, role, root)
        self.writes = defaultdict(set)
        self.reads = defaultdict(set)
        self.displays = defaultdict(set)

    def follow(self, name, args=(), captured=None, keywords=None):
        if name == "routing.portal_navigation.go" and self.page != "共通":
            return {UNKNOWN}
        return super().follow(name, args, captured, keywords)

    def fields(self, scope, values, key, env):
        if isinstance(key, ast.Constant):
            return field_values(values, key.value)
        if isinstance(key, ast.Name):
            names = self.value(scope, key, env)
            if names and all(UNKNOWN not in n for n in names):
                return set().union(*(field_values(values, name) for name in names))
        return field_values(values, None)

    def condition(self, scope, node, env):
        if (
            isinstance(node, ast.Compare)
            and len(node.ops) == 1
            and isinstance(node.ops[0], ast.In)
            and isinstance(node.comparators[0], (ast.List, ast.Tuple))
        ):
            members = [literal(item) for item in node.comparators[0].elts]
            values = self.value(scope, node.left, env)
            if all(isinstance(member, str) for member in members) and all(
                UNKNOWN not in v for v in values
            ):
                return bool(values.intersection(members))
        return super().condition(scope, node, env)

    def transport(self, scope, call, name, env):
        pass

    def value(self, scope, node, env):
        if node is None:
            return {UNKNOWN}
        symbol = self.index.resolve(scope, node)
        if isinstance(node, ast.Name):
            if node.id in env:
                return env[node.id]
            if symbol == "runtime.portal_ui.ctx":
                return {STATE}
        if symbol == "js.window.location.hash":
            return {URL + "location.hash"}
        if isinstance(node, ast.Await):
            return self.value(scope, node.value, env)
        if isinstance(node, ast.Subscript):
            values = self.fields(scope, self.value(scope, node.value, env), node.slice, env)
            if values:
                return values
        if isinstance(node, ast.Call):
            target = self.index.resolve(scope, node.func)
            if isinstance(self.index.functions.get(target), ast.AsyncFunctionDef) and target.startswith(
                "apis."
            ):
                return {API + target + "()"}
            if target in ("runtime.portal_ui.value", "js.document.getElementById") and node.args:
                return {INPUT + (str(literal(node.args[0]) or ast.unparse(node.args[0])))}
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr in ("get", "setdefault")
                and node.args
            ):
                fields = self.fields(scope, self.value(scope, node.func.value, env), node.args[0], env)
                if fields:
                    return fields
            if target in self.index.functions:
                return super().value(scope, node, env)
        if isinstance(node, (ast.IfExp, ast.BoolOp)):
            return super().value(scope, node, env)
        if isinstance(node, (ast.expr, ast.comprehension)) and not isinstance(
            node, (ast.Name, ast.Constant)
        ):
            parts = ast.iter_child_nodes(node)
            origins: set[str] = set()
            for part in parts:
                if isinstance(part, ast.keyword):
                    part = part.value
                if isinstance(part, (ast.expr, ast.comprehension)):
                    origins.update(s for s in self.value(scope, part, env) if s.startswith(ORIGINS))
            if origins:
                return origins
        return super().value(scope, node, env)

    def write(self, scope, line, key, expr, values):
        origins = sorted(v.removeprefix(UNKNOWN) for v in values if v.startswith(ORIGINS))
        expression = ast.unparse(expr).replace("\n", " ")
        self.writes[key].add((scope, line, "、".join(origins) or expression))

    def assign(self, scope, target, expr, env, bindings):
        if isinstance(target, (ast.List, ast.Tuple)):
            source = expr.value if isinstance(expr, ast.Await) else expr
            if (
                isinstance(source, ast.Call)
                and self.index.resolve(scope, source.func) == "asyncio.gather"
            ):
                parts = source.args
            elif isinstance(source, (ast.List, ast.Tuple)):
                parts = source.elts
            else:
                parts = [expr] * len(target.elts)
            for item, part in zip(target.elts, parts):
                self.assign(scope, item, part, env, bindings)
        elif isinstance(target, ast.Name):
            bindings[target.id] = self.value(scope, expr, env)
        elif isinstance(target, ast.Subscript):
            refs = self.value(scope, target.value, env)
            for ref in refs:
                if ref.startswith(REF):
                    self.write(
                        scope, target.lineno, ref.removeprefix(REF), expr, self.value(scope, expr, env)
                    )
            root: ast.expr = target
            while isinstance(root, ast.Subscript):
                if STATE in self.value(scope, root.value, env):
                    key = literal(root.slice)
                    self.write(
                        scope,
                        target.lineno,
                        key if isinstance(key, str) else "〈動的キー〉",
                        expr,
                        self.value(scope, expr, env),
                    )
                    break
                root = root.value

    def block(self, scope, statements, env, returns):
        for node in statements:
            bindings: dict[str, set[str]] = {}
            if isinstance(node, (ast.Assign, ast.AnnAssign)) and node.value is not None:
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    self.assign(scope, target, node.value, env, bindings)
            if isinstance(node, ast.For):
                self.visit(scope, node.iter, env)
                self.assign(scope, node.target, node.iter, env, bindings)
                self.block(scope, node.body, {**env, **bindings}, returns)
                self.block(scope, node.orelse, env.copy(), returns)
                continue
            if super().block(scope, [node], env, returns):
                return True
            for key, values in bindings.items():
                if env.get(key) != {"<組織パス>"}:
                    env[key] = values
        return False

    def visit(self, scope, node, env):
        if isinstance(node, ast.NamedExpr):
            self.assign(scope, node.target, node.value, env, env)
        if isinstance(node, ast.Call):
            target = self.index.resolve(scope, node.func)
            if isinstance(node.func, ast.Attribute) and node.func.attr == "update":
                if STATE in self.value(scope, node.func.value, env):
                    for kw in node.keywords:
                        self.write(
                            scope,
                            kw.value.lineno,
                            kw.arg or "〈動的キー〉",
                            kw.value,
                            self.value(scope, kw.value, env),
                        )
            if (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "setdefault"
                and len(node.args) == 2
            ):
                if STATE in self.value(scope, node.func.value, env):
                    for source in self.value(scope, node, env):
                        if source.startswith(KEY):
                            self.write(
                                scope,
                                node.lineno,
                                source.removeprefix(KEY),
                                node.args[1],
                                self.value(scope, node.args[1], env),
                            )
            if isinstance(node.func, ast.Attribute) and node.func.attr == "append" and node.args:
                for source in self.value(scope, node.func.value, env):
                    if source.startswith(REF):
                        item = node.args[0]
                        self.write(
                            scope,
                            node.lineno,
                            source.removeprefix(REF),
                            item,
                            self.value(scope, item, env),
                        )
                        if isinstance(item, ast.Name):
                            env[item.id] = env.get(item.id, set()) | {source}
            if target.startswith("puepy.t.") or target == "components.controls.field":
                args = [
                    *node.args,
                    *(kw.value for kw in node.keywords if kw.arg and not kw.arg.startswith("on_")),
                ]
                for arg in args:
                    for source in self.value(scope, arg, env):
                        if source.startswith(KEY):
                            self.displays[source.removeprefix(KEY)].add((scope, node.lineno))
        if scope.startswith(("components.", "pages.", "runtime.portal_shell.")) and (
            isinstance(node, ast.Subscript)
            or isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "get"
        ):
            for source in self.value(scope, node, env):
                if source.startswith(KEY):
                    self.reads[source.removeprefix(KEY)].add((scope, node.lineno))
        super().visit(scope, node, env)


def state_tables():
    index = SourceIndex([WEB])
    common = StateCalls(index, (), "共通")
    for scope in ("app.start", "app.poll_badge", NAVIGATION, "runtime.portal_shell.Portal.populate"):
        common.follow(scope)
    login = StateCalls(index, (), "ログイン")
    login.follow("pages.organization.login.login_page")
    groups = defaultdict(list)
    groups["ログイン"].append(login)
    groups["共通"].append(common)
    for scan, _ in registered_calls(index, (), WEB, StateCalls):
        groups[scan.page].append(scan)
    tables = {}
    for page, scans in groups.items():
        shared = StateCalls(index, (), page)
        if page not in ("ログイン", "共通"):
            shared.follow(NAVIGATION)
        tables[page] = state_table(index, scans, (common, shared))
    return tables


def state_table(index, scans, shared):
    def link(scope, line, label):
        path = index.paths[scope].relative_to(WEB.parents[3])
        return f"[{label}](../../{path}#L{line})"

    def consumers(values):
        first: dict[str, int] = {}
        for scope, line in sorted(values):
            first.setdefault(scope, line)
        return "<br>".join(link(scope, line, scope) for scope, line in first.items())

    def code(value):
        return "`" + value.replace("|", r"\|").replace("`", "′") + "`"

    writes: defaultdict[str, set[tuple[str, int, str]]] = defaultdict(set)
    reads: defaultdict[str, set[tuple[str, int]]] = defaultdict(set)
    displays: defaultdict[str, set[tuple[str, int]]] = defaultdict(set)
    for scan in scans:
        for dest, source in ((writes, scan.writes), (reads, scan.reads), (displays, scan.displays)):
            for key, values in source.items():
                dest[key].update(values)
    keys = writes.keys() | reads.keys() | displays.keys()
    for key in keys:
        common, navigation = shared
        writes[key].update(navigation.writes.get(key, ()))
        writes[key].update(
            item
            for item in common.writes.get(key, ())
            if item[0] in ("app.start", "app.poll_badge", "runtime.portal_session.refresh_session")
        )
        displays[key].update(
            item for item in common.displays.get(key, ()) if item[0].startswith("runtime.portal_shell.")
        )
        reads[key].update(
            item for item in common.reads.get(key, ()) if item[0].startswith("runtime.portal_shell.")
        )
    rows = [
        "| 入力・API応答・代入式（更新箇所） | ctx のキー | 表示先のコンポーネント |",
        "| --- | --- | --- |",
    ]
    for key in sorted(writes.keys() | reads.keys() | displays.keys()):
        origins = "<br>".join(
            code(source) + " " + link(scope, line, "代入") for scope, line, source in sorted(writes[key])
        )
        display = consumers(displays[key])
        if not display and reads[key]:
            display = "描画処理で参照　" + consumers(reads[key])
        rows.append(
            f"| {origins or 'この経路で代入未特定'} | {code(key)} | {display or '表示先未特定'} |"
        )
    if len(rows) == 2:
        rows.append("| この画面で追跡できた入出力なし | — | — |")
    return rows
