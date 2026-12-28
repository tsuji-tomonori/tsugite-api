"""画面の表示・操作から通信処理をたどり、FastAPIの操作との対応を求める。"""

import ast
from collections import defaultdict
from itertools import product

from app.authorization.contract import bindings
from tsugite_db.source_docs import read_source

from .effects import FUNCTION, ROOT, SourceIndex, literal
from .manual_usage import GUARDED, ORIGIN, USER_URL, required_prefix
from .screen_links import screen_role
from .workspace_usage import ADMIN, ROLES, WorkspacePath, role_condition

WEB = ROOT / "packages/frontend/src/web_app"
PORTAL = {"apis.client.api", "apis.client.request_rows", "apis.client.request_object"}
HTTP = {"apis.invocation.fetch", "pyodide.http.pyfetch"}
NAVIGATION = "routing.portal_navigation.load"
UNKNOWN = "{}"


class ScreenCalls:
    def __init__(self, index, routes, page, role=None, root=WEB):
        self.index = index
        self.root = root
        self.routes = routes
        self.page = page
        self.role = role
        self.workspace = WorkspacePath.from_screen(page)
        self.calls = set()
        self.unknown = set()
        self.callbacks = {}
        self.callback_ids = {}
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
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            result = self.condition(scope, node.operand, env)
            return None if result is None else not result
        if isinstance(node, ast.BoolOp):
            tests = [self.condition(scope, item, env) for item in node.values]
            decisive = isinstance(node.op, ast.Or)
            return decisive if decisive in tests else None if None in tests else not decisive
        if self.role:
            role = role_condition(scope, node, self.role)
            if role is not None:
                return role
            if "parts" in env and env["parts"] == {"<組織パス>"}:
                known = self.workspace.condition(node)
                if known is not None:
                    return known
            if (
                isinstance(node, ast.Compare)
                and isinstance(node.ops[0], ast.In)
                and self.index.resolve(scope, node.comparators[0])
                in (
                    {"actions.workspace.KINDS", "KINDS"}
                    if scope.startswith("actions.workspace.")
                    else {"actions.workspace.KINDS"}
                )
            ):
                kinds = self.constant("actions.workspace", "KINDS")
                roots = self.value(scope, node.left, env)
                if isinstance(kinds, set) and len(roots) == 1 and UNKNOWN not in roots:
                    return next(iter(roots)) in kinds
        if isinstance(node, (ast.Name, ast.Attribute)):
            values = self.value(scope, node, env)
            if values == {"<真>"}:
                return True
            if values == {"<偽>"} or values == {"<なし>"}:
                return False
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
        if isinstance(node, ast.Constant) and node.value is None:
            return {"<なし>"}
        if (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Name)
            and env.get(node.value.id) == {"<組織パス>"}
        ):
            i = literal(node.slice)
            if isinstance(i, int) and 0 <= i < len(self.workspace.known):
                return {self.workspace.known[i]}
        if (
            isinstance(node, ast.Call)
            and self.index.resolve(scope, node.func) == "len"
            and node.args
            and isinstance(node.args[0], ast.Name)
            and env.get(node.args[0].id) == {"<組織パス>"}
            and not self.workspace.open_tail
        ):
            return {str(len(self.workspace.known))}
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return {str(node.value)}
        if isinstance(node, ast.Attribute) and node.attr == "managed":
            return {
                v.removeprefix("<組織>")
                for v in self.value(scope, node.value, env)
                if v.startswith("<組織>")
            } or {UNKNOWN}
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
            options = set()
            for term in node.values:
                values = self.value(scope, term, env)
                options.update(values - {"<なし>"})
                if values and all(v in self.index.functions or v in self.callbacks for v in values):
                    break
            return options or {"<なし>"}
        if (
            isinstance(node, ast.Attribute)
            and node.attr == "value"
            and isinstance(node.value, ast.Call)
            and self.index.resolve(scope, node.value.func) == "js.document.getElementById"
            and node.value.args
            and self.value(scope, node.value.args[0], env) == {"manual-url"}
        ):
            return {USER_URL}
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
            if name == "components.workspace.UnitView":
                fields = [
                    n.target.id
                    for n in self.index_class(name).body
                    if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)
                ]
                arguments = dict(zip(fields, node.args))
                arguments.update((kw.arg, kw.value) for kw in node.keywords if kw.arg)
                return {"<組織>" + v for v in self.value(scope, arguments.get("managed"), env)}
            if name == "str" and node.args and self.value(scope, node.args[0], env) == {USER_URL}:
                return {USER_URL}
            if isinstance(node.func, ast.Attribute):
                if node.func.attr == "strip" and self.value(scope, node.func.value, env) == {USER_URL}:
                    return {USER_URL}
                if node.func.attr == "get" and isinstance(node.func.value, ast.Dict) and node.args:
                    keys = self.value(scope, node.args[0], env)
                    return set().union(
                        *(
                            self.value(scope, val, env)
                            for key, val in zip(node.func.value.keys, node.func.value.values)
                            if UNKNOWN in keys or literal(key) in keys
                        )
                    ) or {"<なし>"}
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
                and (
                    ast.unparse(self.index.functions[name].returns) == "str"
                    or (
                        isinstance(self.index.functions[name].returns, ast.Subscript)
                        and self.index.resolve(name, self.index.functions[name].returns.value)
                        == "collections.abc.Callable"
                    )
                )
            ):
                return self.follow(name, self.arguments(scope, node.args, env))
        if self.index.resolve(scope, node) == "apis.client.prefix" or (
            scope.startswith("apis.client.") and isinstance(node, ast.Name) and node.id == "prefix"
        ):
            return {"/api"}
        symbol = self.index.resolve(scope, node)
        if symbol in self.index.functions:
            captured = self.closure(scope, symbol, env)
            if captured:
                binding = symbol, self.bindings_key(captured)
                token = self.callback_ids.setdefault(binding, f"<関数 {len(self.callbacks)}>")
                self.callbacks[token] = (symbol, captured.copy())
                return {token}
            return {symbol}
        return {UNKNOWN}

    @staticmethod
    def bindings_key(values):
        return tuple(sorted((key, tuple(sorted(v))) for key, v in values.items()))

    def index_class(self, name):
        module, _, cls = name.rpartition(".")
        tree = read_source(self.root.joinpath(*module.split(".")).with_suffix(".py")).tree
        return next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)

    def constant(self, module, key):
        tree = read_source(self.root.joinpath(*module.split(".")).with_suffix(".py")).tree
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == key for t in n.targets
            ):
                if isinstance(n.value, ast.Dict):
                    keys = {literal(k) for k in n.value.keys}
                    return keys if all(isinstance(k, str) for k in keys) else None
                return literal(n.value)
        return None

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
            if path == USER_URL:
                self.unknown.add(
                    (
                        scope,
                        call.lineno,
                        "利用者指定の任意URL",
                        "入力したHTTP(S) URL・メソッド。APIキー未選択時は外部URLも指定可能",
                    )
                )
                continue
            if path.startswith(GUARDED):
                prefix = path.removeprefix(GUARDED)
                self.unknown.add(
                    (
                        scope,
                        call.lineno,
                        "条件付き経路",
                        f"APIキー選択時、同一ポータルの `{prefix}` 配下。[送信前の検査](../../../packages/frontend/src/web_app/apis/manual.py)。メソッドと個別の送信先は入力値",
                    )
                )
                continue
            path = path.partition("?")[0]
            if name in PORTAL:
                path = "/api" + path
            elif path == "/entry.json" or "/oauth2/" in path or scope == "apis.portal_auth.request":
                continue
            if not path.startswith("/api/"):
                self.unknown.add((scope, call.lineno, "未特定", "静的解析で送信先を特定できず"))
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
                self.unknown.add((scope, call.lineno, "未特定", "静的解析で送信先を特定できず"))

    def follow(self, name, args=(), captured=None, keywords=None):
        if name not in self.index.functions or name in self.active:
            return {UNKNOWN}
        fn = self.index.functions[name]
        env = dict(captured or {})
        params = fn.args.args
        for param, default in zip(reversed(params), reversed(fn.args.defaults)):
            env[param.arg] = self.value(name, default, env)
        for param, default in zip(fn.args.kwonlyargs, fn.args.kw_defaults):
            if default is not None:
                env[param.arg] = self.value(name, default, env)
        env.update((p.arg, v) for p, v in zip(params, args))
        env.update(keywords or {})
        if "self" in {p.arg for p in params}:
            env["self"] = {name.rpartition(".")[0]}
        key = (name, self.bindings_key(env))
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
            if isinstance(node, (ast.For, ast.AsyncFor)):
                self.visit(scope, node.iter, env)
                self.block(scope, node.body, env.copy(), returns)
                self.block(scope, node.orelse, env.copy(), returns)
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
            if isinstance(node, (ast.Assign, ast.Return)):
                if node.value is not None and any(
                    isinstance(expr, ast.Call) for expr in ast.walk(node.value)
                ):
                    self.visit(scope, node.value, env)
            else:
                self.visit(scope, node, env)
            if (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Await)
                and isinstance(node.value.value, ast.Call)
            ):
                call = node.value.value
                name = self.symbol(scope, call.func, env)
                if (
                    name == "apis.manual.apply_key"
                    and len(call.args) >= 2
                    and isinstance(call.args[0], ast.Name)
                    and self.value(scope, call.args[0], env) == {USER_URL}
                    and isinstance(call.args[1], ast.Call)
                    and self.index.resolve(scope, call.args[1].func) == "str"
                    and len(call.args[1].args) == 1
                    and self.index.resolve(scope, call.args[1].args[0]) == "js.window.location.origin"
                ):
                    fn = self.index.functions[name]
                    prefix = required_prefix(
                        fn,
                        {
                            fn.args.args[1].arg: ORIGIN,
                            "client.prefix": self.constant("apis.client", "prefix"),
                        },
                    )
                    if prefix:
                        env[call.args[0].id] = {GUARDED + prefix}
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        if (
                            isinstance(node.value, ast.BoolOp)
                            and self.role
                            and (truth := self.condition(scope, node.value, env)) is not None
                        ):
                            env[target.id] = {"<真>" if truth else "<偽>"}
                        else:
                            env[target.id] = self.value(scope, node.value, env)
                    elif isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                        for element, expr in zip(target.elts, node.value.elts):
                            if isinstance(element, ast.Name):
                                env[element.id] = self.value(scope, expr, env)
                    elif (
                        isinstance(target, ast.Tuple)
                        and len(target.elts) == 2
                        and isinstance(node.value, ast.Call)
                        and self.symbol(scope, node.value.func, env) == "actions.workspace.location"
                        and self.role
                    ):
                        env[ast.unparse(target.elts[0])] = {self.workspace.root}
                        env[ast.unparse(target.elts[1])] = {"<組織パス>"}
            if isinstance(node, ast.Raise):
                return True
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

    def invoke_callbacks(self, scope, callback, arguments, env):
        found = False
        for value in sorted(self.value(scope, callback, env)):
            target, captured = self.callbacks.get(value, (value, self.closure(scope, value, env)))
            if target in self.index.functions:
                found = True
                if target != NAVIGATION:
                    self.follow(target, self.arguments(scope, arguments, env), captured)
        return found

    def visit(self, scope, node, env):
        if isinstance(node, (*FUNCTION, ast.ClassDef)):
            return
        if isinstance(node, ast.BoolOp):
            for term in node.values:
                self.visit(scope, term, env)
                if self.condition(scope, term, env) is isinstance(node.op, ast.Or):
                    break
            return
        if isinstance(node, ast.IfExp):
            self.visit(scope, node.test, env)
            result = self.condition(scope, node.test, env)
            if result is not False:
                self.visit(scope, node.body, env)
            if result is not True:
                self.visit(scope, node.orelse, env)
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
                if self.invoke_callbacks(scope, callback, node.args[offset:], env):
                    for arg in node.args[offset:]:
                        self.visit(scope, arg, env)
                    return
            if isinstance(node.func, ast.Name) and node.func.id in env:
                self.invoke_callbacks(scope, node.func, node.args, env)
            if name in self.index.functions and name != NAVIGATION:
                args = self.arguments(scope, node.args, env)
                keywords = {kw.arg: self.value(scope, kw.value, env) for kw in node.keywords if kw.arg}
                self.follow(name, args, self.closure(scope, name, env), keywords)
            for argument in [*node.args, *(kw.value for kw in node.keywords)]:
                if (
                    name in self.index.functions
                    and isinstance(argument, (ast.Name, ast.Attribute))
                    and self.symbol(scope, argument, env) in self.index.functions
                ):
                    continue
                self.visit(scope, argument, env)
            return
        if isinstance(node, (ast.Name, ast.Attribute)):
            name = self.symbol(scope, node, env)
            if name in self.index.functions and name != NAVIGATION:
                self.follow(name, captured=self.closure(scope, name, env))
            return
        for child in ast.iter_child_nodes(node):
            self.visit(scope, child, env)


def registered_calls(index, routes, root, scan_type, screen_roles=None):
    permissions = bindings("screens")
    seen = set()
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
                if key in seen:
                    raise ValueError(f"画面ルートが重複しています {key}")
                seen.add(key)
                workspace = (
                    index.resolve(module, fields.get("load_data")) == "actions.workspace.load_workspace"
                )
                for role in (
                    ((ADMIN,) if permissions.get(key) == "admin" else ROLES) if workspace else (None,)
                ):
                    scan = scan_type(index, routes, key, role, root)
                    for field in ("title", "view", "heading_action", "restore_history"):
                        if field in fields:
                            scan.visit(module, fields[field], {})
                    if loader := fields.get("load_data"):
                        if isinstance(loader, ast.Lambda):
                            scan.visit(module, loader.body, {loader.args.args[0].arg: {key}})
                        else:
                            scan.follow(index.resolve(module, loader), [{key}])
                    yield scan, label


def screen_usage(routes, root=WEB, *, screen_roles=None):
    index = SourceIndex([root])
    labels = {}
    usages: dict[str, set[tuple[str, str]]] = {}
    unresolved = defaultdict(set)

    roles = defaultdict(set)

    def collect(scan, label):
        key = scan.page
        labels[key] = label
        usages.setdefault(key, set()).update(scan.calls)
        if scan.role:
            for op in scan.calls:
                roles[key, op].add(scan.role)
        for location in scan.unknown:
            unresolved[location].add(key)

    for scan, label in registered_calls(index, routes, root, ScreenCalls, screen_roles):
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
                "components.guide_video.Player.find",
                "components.guide_video.Player.load",
            ),
        ),
        ("ポータル起動", ("app.start",)),
    ):
        scan = ScreenCalls(index, routes, label)
        for func in functions:
            scan.follow(func)
        collect(scan, label)
    return labels, usages, unresolved, index, roles


def usage_page(routes, links, grid, *, screen_roles=None):
    labels, usages, unresolved, index, roles = screen_usage(routes, screen_roles=screen_roles)

    def screen(key):
        return key if key == labels[key] else f"{labels[key]}（`{key}`）"

    def api(key):
        path, method = key
        title, file = links[key]
        return f"[{method} `{path}`]({file}) {title}"

    def listed(values):
        return "<br>".join(values) or "検出なし"

    def screen_api(key, op):
        permitted = roles.get((key, op), set())
        suffix = (
            "（" + "・".join(role for role in ROLES if role in permitted) + "）"
            if permitted and permitted != set(ROLES)
            else ""
        )
        return api(op) + suffix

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
        "固定経路は登録されたAPIテンプレート単位で示し、手動送信の条件付き経路と任意URLは末尾に示します。組織画面の括弧内は表示・操作に必要な権限です。詳細用の前方一致ルートには旧URLの操作も含みます。認可定義は[権限一覧](authorization.md)を参照してください。",
        "",
        "ブラウザーE2EのJUnit証跡にある「通信照合」で、画面・メソッド・APIテンプレートを照合できます。未観測の操作は未検証として扱います。",
        "",
        "起動、ログイン、ログイン後の共通操作は専用の行にまとめています。「検出なし」は画面固有の経路を静的に検出できなかったことを示します。",
        "",
        "## 画面別",
        "",
        *grid(
            ["画面（ルート）", "呼び出す可能性があるAPI"],
            [(screen(k), listed(screen_api(k, op) for op in sorted(usages[k]))) for k in sorted(usages)],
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
                "## 動的な送信先",
                "",
                *grid(
                    ["画面", "分類", "送信先・条件", "送信処理"],
                    [
                        (
                            listed(screen(k) for k in sorted(keys)),
                            kind,
                            detail,
                            f"[`{func}`](../../../{index.paths[func].relative_to(ROOT).as_posix()}#L{line})",
                        )
                        for (func, line, kind, detail), keys in sorted(unresolved.items())
                    ],
                ),
            ]
        )
    return lines
