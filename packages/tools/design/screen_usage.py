"""画面の表示・操作から通信処理をたどり、FastAPIの操作との対応を求める。"""

import ast
from collections import defaultdict
from itertools import product

from tsugite_db.source_docs import read_source

from .effects import FUNCTION, ROOT, SourceIndex, literal
from .screen_links import screen_role

WEB = ROOT / "packages/frontend/src/web_app"
PORTAL = {"apis.client.api", "apis.client.request_rows", "apis.client.request_object"}
HTTP = {"apis.invocation.fetch", "pyodide.http.pyfetch"}
NAVIGATION = "routing.portal_navigation.load"
UNKNOWN = "{}"


class ScreenCalls:
    def __init__(self, index, routes, page):
        self.index = index
        self.routes = routes
        self.page = page
        self.calls = set()
        self.unknown = set()
        self.memo = {}
        self.active = set()

    def symbol(self, scope, node, env):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            for cls in env.get(node.value.id, ()):
                method = f"{cls}.{node.attr}"
                if method in self.index.functions:
                    return method
        return self.index.resolve(scope, node)

    def condition(self, scope, node, env):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "startswith"
            and len(node.args) == 1
        ):
            strings = self.value(scope, node.func.value, env)
            prefix = literal(node.args[0])
            if len(strings) == 1 and isinstance(prefix, str) and UNKNOWN not in next(iter(strings)):
                return next(iter(strings)).startswith(prefix)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left = self.value(scope, node.left, env)
            right = self.value(scope, node.comparators[0], env)
            if len(left) == len(right) == 1 and all(UNKNOWN not in s for s in left | right):
                if isinstance(node.ops[0], ast.Eq):
                    return left == right
                if isinstance(node.ops[0], ast.NotEq):
                    return left != right
        return None

    def value(self, scope, node, env):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return {node.value}
        if isinstance(node, ast.Name) and node.id in env:
            return env[node.id]
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            return {
                a + b
                for a, b in product(
                    self.value(scope, node.left, env), self.value(scope, node.right, env)
                )
            }
        if isinstance(node, ast.JoinedStr):
            parts = [
                self.value(scope, part.value if isinstance(part, ast.FormattedValue) else part, env)
                for part in node.values
            ]
            return {"".join(row) for row in product(*parts)}
        if isinstance(node, ast.IfExp):
            test = self.condition(scope, node.test, env)
            return set().union(
                *(
                    self.value(scope, v, env)
                    for v, use in ((node.body, test is not False), (node.orelse, test is not True))
                    if use
                )
            )
        if isinstance(node, ast.Call):
            name = self.symbol(scope, node.func, env)
            if name in self.index.scopes and name not in self.index.functions:
                return {name}
            if (
                name == "str"
                and node.args
                and self.index.resolve(scope, node.args[0]) == "js.window.location.origin"
            ):
                return {""}
            if name == "runtime.portal_ui.route":
                return {self.page}
            if (
                name in self.index.functions
                and self.index.functions[name].returns
                and ast.unparse(self.index.functions[name].returns) == "str"
            ):
                return self.follow(name, self.arguments(scope, node.args, env))
        if self.index.resolve(scope, node) == "apis.client.prefix" or (
            scope.startswith("apis.client.") and isinstance(node, ast.Name) and node.id == "prefix"
        ):
            return {"/api"}
        return {UNKNOWN}

    def arguments(self, scope, nodes, env):
        return [self.value(scope, arg, env) for arg in nodes]

    def transport(self, scope, call, name, env):
        keywords = {kw.arg: kw.value for kw in call.keywords}
        url = call.args[0] if call.args else keywords.get("path", keywords.get("url"))
        method = keywords.get("method")
        if name in PORTAL and len(call.args) > 1:
            method = call.args[1]
        methods = self.value(scope, method, env) if method else {"GET"}
        if any(kw.arg is None for kw in call.keywords):
            methods = {verb for _, verb in self.routes}
        for path in self.value(scope, url, env):
            path = path.partition("?")[0]
            if name in PORTAL:
                path = "/api" + path
            elif path == "/entry.json" or "/oauth2/" in path or scope == "apis.portal_auth.request":
                continue
            if not path.startswith("/api/"):
                self.unknown.add((scope, call.lineno))
                continue
            parts = path.split("/")
            matches = set()
            for route, verb in self.routes:
                spec = route.split("/")
                if verb not in methods or len(parts) != len(spec):
                    continue
                if all(
                    actual == template or template.startswith("{")
                    for actual, template in zip(parts, spec, strict=True)
                ):
                    matches.add((route, verb))
            if not matches and len(parts) > 3 and parts[-1] and not parts[-1].replace(UNKNOWN, ""):
                # 応答から渡される複合キーは複数のパス要素を含む。
                prefix = "/".join(parts[:-1]) + "/"
                matches = {
                    (r, m)
                    for r, m in self.routes
                    if m in methods
                    and r.startswith(prefix)
                    and all(s.startswith("{") for s in r[len(prefix) :].split("/"))
                }
            if matches:
                self.calls.update(matches)
            else:
                self.unknown.add((scope, call.lineno))

    def follow(self, name, args=(), captured=None, keywords=None):
        if name not in self.index.functions or name in self.active:
            return {UNKNOWN}
        fn = self.index.functions[name]
        env = dict(captured or {})
        params = fn.args.args
        for param, default in zip(reversed(params), reversed(fn.args.defaults)):
            env[param.arg] = {literal(default)} if isinstance(literal(default), str) else {UNKNOWN}
        env.update((p.arg, v) for p, v in zip(params, args))
        env.update(keywords or {})
        if "self" in {p.arg for p in params}:
            env["self"] = {name.rpartition(".")[0]}
        key = (name, tuple(sorted((k, tuple(sorted(v))) for k, v in env.items())))
        if key not in self.memo:
            self.active.add(name)
            returns: set[str] = set()
            self.block(name, fn.body, env, returns)
            self.active.remove(name)
            self.memo[key] = returns or {UNKNOWN}
        return self.memo[key]

    def block(self, scope, statements, env, returns):
        for node in statements:
            if isinstance(node, (*FUNCTION, ast.ClassDef)):
                continue
            if isinstance(node, ast.Try):
                self.block(scope, node.body, env, returns)
                for handler in node.handlers:
                    self.block(scope, handler.body, env.copy(), returns)
                self.block(scope, node.orelse, env, returns)
                self.block(scope, node.finalbody, env, returns)
                continue
            if isinstance(node, (ast.With, ast.AsyncWith)):
                for item in node.items:
                    self.visit(scope, item.context_expr, env)
                if self.block(scope, node.body, env, returns):
                    return True
                continue
            if isinstance(node, ast.If):
                self.visit(scope, node.test, env)
                test = self.condition(scope, node.test, env)
                choices = [(node.body, test is not False), (node.orelse, test is not True)]
                branches = []
                for body, possible in choices:
                    branch = env.copy()
                    if possible and not self.block(scope, body, branch, returns):
                        branches.append(branch)
                if not branches:
                    return True
                for key in set().union(*(b.keys() for b in branches)):
                    env[key] = set().union(*(b.get(key, {UNKNOWN}) for b in branches))
                continue
            self.visit(scope, node, env)
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        env[target.id] = self.value(scope, node.value, env)
            if isinstance(node, ast.Return):
                returns.update(self.value(scope, node.value, env))
                return True
        return False

    def closure(self, scope, target, env):
        parent = target.rpartition(".")[0]
        return (
            env
            if parent in self.index.functions and (scope == parent or scope.startswith(parent + "."))
            else None
        )

    def visit(self, scope, node, env):
        if isinstance(node, (*FUNCTION, ast.ClassDef)):
            return
        if isinstance(node, ast.Call):
            name = self.symbol(scope, node.func, env)
            if name in PORTAL | HTTP:
                self.transport(scope, node, name, env)
                return
            offset = (
                1
                if name == "runtime.portal_ui.action"
                else 2
                if name == "components.controls.btn" or name == "btn"
                else 0
            )
            if offset and len(node.args) >= offset:
                callback = node.args[offset - 1]
                target = self.symbol(scope, callback, env)
                if target in self.index.functions:
                    if target != NAVIGATION:
                        self.follow(
                            target,
                            self.arguments(scope, node.args[offset:], env),
                            self.closure(scope, target, env),
                        )
                    for arg in node.args[offset:]:
                        self.visit(scope, arg, env)
                    return
            if name in self.index.functions and name != NAVIGATION:
                args = self.arguments(scope, node.args, env)
                keywords = {kw.arg: self.value(scope, kw.value, env) for kw in node.keywords if kw.arg}
                self.follow(name, args, self.closure(scope, name, env), keywords)
            for argument in [*node.args, *(kw.value for kw in node.keywords)]:
                self.visit(scope, argument, env)
            return
        if isinstance(node, (ast.Name, ast.Attribute)):
            name = self.symbol(scope, node, env)
            if name in self.index.functions and name != NAVIGATION:
                self.follow(name, captured=self.closure(scope, name, env))
            return
        for child in ast.iter_child_nodes(node):
            self.visit(scope, child, env)


def screen_usage(routes, root=WEB, *, screen_roles=None):
    index = SourceIndex([root])
    labels = {}
    usages = {}
    unresolved = defaultdict(set)

    def collect(scan, label):
        key = scan.page
        if key in usages:
            raise ValueError(f"画面ルートが重複しています {key}")
        labels[key] = label
        usages[key] = scan.calls
        for location in scan.unknown:
            unresolved[location].add(key)

    for path in sorted((root / "pages").glob("*/*.py")):
        tree = read_source(path).tree
        module = ".".join(path.relative_to(root).with_suffix("").parts)
        for assignment in tree.body:
            if not isinstance(assignment, ast.Assign) or not any(
                isinstance(t, ast.Name) and t.id == "SCREENS" for t in assignment.targets
            ):
                continue
            if not isinstance(assignment.value, (ast.Tuple, ast.List)):
                raise ValueError(f"{path}: 画面の登録形式を確認してください")
            for call in assignment.value.elts:
                if (
                    not isinstance(call, ast.Call)
                    or index.resolve(module, call.func) != "routing.screen_registry.Screen"
                ):
                    raise ValueError(f"{path}: Screenの生成元を確認してください")
                fields: dict[str, ast.expr] = dict(
                    zip(("path", "title", "view", "load_data"), call.args)
                )
                fields.update((kw.arg, kw.value) for kw in call.keywords if kw.arg)
                key = literal(fields["path"])
                if not isinstance(key, str):
                    raise ValueError(f"{path}: 画面ルートを特定できません")
                if screen_roles is not None:
                    screen_roles[key] = screen_role(
                        key, literal(fields.get("purpose")), literal(fields.get("description"))
                    )
                label = literal(fields["title"]) or (ast.get_docstring(tree) or key).partition("画面")[
                    0
                ].partition("と操作先")[0].removesuffix("の")
                scan = ScreenCalls(index, routes, key)
                for field in ("title", "view", "heading_action", "restore_history"):
                    if field in fields:
                        scan.visit(module, fields[field], {})
                if loader := fields.get("load_data"):
                    if isinstance(loader, ast.Lambda):
                        scan.visit(module, loader.body, {loader.args.args[0].arg: {key}})
                    else:
                        scan.follow(index.resolve(module, loader), [{key}])
                collect(scan, label)

    for label, functions in (
        ("ログイン", ("pages.organization.login.login_page", "apis.portal_auth.PortalLogin.submit")),
        (
            "ログイン後の共通操作",
            (
                NAVIGATION,
                "app.poll_badge",
                "runtime.portal_session.logout",
                "components.header_search.header_search",
            ),
        ),
        ("ポータル起動", ("app.start",)),
    ):
        scan = ScreenCalls(index, routes, label)
        for func in functions:
            scan.follow(func)
        collect(scan, label)
    return labels, usages, unresolved, index


def usage_page(routes, links, grid, *, screen_roles=None):
    labels, usages, unresolved, index = screen_usage(routes, screen_roles=screen_roles)

    def screen(key):
        return key if key == labels[key] else f"{labels[key]}（`{key}`）"

    def api(key):
        path, method = key
        title, file = links[key]
        return f"[{method} `{path}`]({file}) {title}"

    def listed(values):
        return "<br>".join(values) or "検出なし"

    callers = defaultdict(list)
    for key in sorted(usages):
        for operation in usages[key]:
            callers[operation].append(screen(key))
    lines = [
        "# 画面とバックエンドAPIの対応表",
        "",
        "[画面からAPIを探す](#画面別) · [APIから画面を探す](#api別) · [API操作一覧](README.md) · [画面仕様書](../screens.md)",
        "",
        "画面の登録、初期表示、ボタンやフォームの処理をたどり、HTTPメソッドとパスをFastAPIの登録内容に照合しています。共有部品の条件分岐や権限により、実際に呼び出す操作は変わります。",
        "",
        "起動、ログイン、ログイン後の共通操作は専用の行にまとめています。「検出なし」は画面固有の経路を静的に検出できなかったことを示します。",
        "",
        "## 画面別",
        "",
        *grid(
            ["画面（ルート）", "呼び出す可能性があるAPI"],
            [(screen(k), listed(api(op) for op in sorted(usages[k]))) for k in sorted(usages)],
        ),
        "",
        "## API別",
        "",
        *grid(
            ["API操作", "呼び出し元の画面"], [(api(op), listed(callers[op])) for op in sorted(routes)]
        ),
    ]
    if unresolved:
        lines.extend(
            [
                "",
                "## 送信先を特定できない通信",
                "",
                *grid(
                    ["画面", "送信処理"],
                    [
                        (
                            listed(screen(k) for k in sorted(keys)),
                            f"[`{func}`](../../../{index.paths[func].relative_to(ROOT).as_posix()}#L{line})",
                        )
                        for (func, line), keys in sorted(unresolved.items())
                    ],
                ),
            ]
        )
    return lines
