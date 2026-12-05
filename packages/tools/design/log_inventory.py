"""APIの登録情報・Lambdaの配備定義・構造化ログの出力箇所から運用ログ一覧を生成する。"""

import ast
import json
from collections import defaultdict
from functools import cache

from fastapi import FastAPI
from fastapi.routing import APIRoute, iter_route_contexts
from starlette.routing import Mount

from .effects import ROOT, SourceIndex, body_nodes
from .generate import catalog, dependencies, grid, symbol


def event_names(expr):
    if isinstance(expr, ast.IfExp):
        return event_names(expr.body) | event_names(expr.orelse)
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return {expr.value}
    return {"実行時の値: " + ast.unparse(expr)}


class LogIndex:
    def __init__(self, source):
        self.source = source

    @cache
    def inspect(self, func):
        source = self.source
        function = source.functions[func]
        nodes = list(body_nodes(function))
        calls = [node for node in nodes if isinstance(node, ast.Call)]
        targets = {source.resolve(func, call.func) for call in calls}
        writes = "tsugite_logging.write_event" in targets
        reached = {
            source.resolve(func, node)
            for node in nodes
            if isinstance(node, (ast.Name, ast.Attribute)) and isinstance(node.ctx, ast.Load)
        }
        if "tsugite_logging.DependencyHandler" in targets:
            reached.add("tsugite_logging.DependencyHandler.emit")
        events = set()
        for call in calls:
            target = source.resolve(func, call.func)
            if target == "app.core.diagnostics.emit" or (
                writes
                and target == "tsugite_logging.record.log_record"
                and func != "app.core.diagnostics.emit"
            ):
                for event in event_names(call.args[0]):
                    events.add((event, source.paths[func].relative_to(ROOT).as_posix(), call.lineno))
        return events, reached & source.functions.keys()

    def trace(self, roots):
        seen, events = set(), set()
        pending = list(roots)
        while pending:
            func = pending.pop()
            if func in seen or func not in self.source.functions:
                continue
            seen.add(func)
            sites, targets = self.inspect(func)
            events.update(sites)
            pending.extend(targets - seen)
        return events


def middleware(app):
    return [
        symbol(layer.kwargs["dispatch"]) for layer in app.user_middleware if "dispatch" in layer.kwargs
    ]


def event_cell(sites):
    groups = defaultdict(list)
    for event, path, line in sorted(sites):
        groups[event].append(f"[{path.rsplit('/', 1)[-1]}:{line}](../../../{path}#L{line})")
    return "<br>".join(f"`{event}` " + "、".join(links) for event, links in groups.items()) or "検出なし"


def inventory_inputs():
    from app.main import app
    from sample_api.main import app as samples

    _, demo = catalog(True)
    _, production = catalog(False)
    routes = {}
    for key, (route, op) in (demo | production).items():
        roots = [*middleware(app), *(symbol(fn) for fn in dependencies(route.dependant))]
        routes[key] = (op["summary"], roots, key in production)
    products = []
    for mount in samples.routes:
        if not isinstance(mount, Mount):
            continue
        product = mount.app
        if not isinstance(product, FastAPI):
            continue
        for route in iter_route_contexts(product.routes):
            if not isinstance(route.original_route, APIRoute) or not route.methods:
                continue
            for method in sorted(route.methods):
                path = route.path_format
                op = product.openapi()["paths"][path][method.lower()]
                roots = [
                    *middleware(samples),
                    *middleware(product),
                    *(symbol(fn) for fn in dependencies(route.dependant)),
                ]
                products.append((mount.path + path, method, op["summary"], roots))
    return routes, products


OUTPUT = ROOT / "docs/generated/infra/log-events.md"


def document(resources):
    names = {
        key: res["Metadata"]["Tsugite"]["Name"]
        for key, res in resources.items()
        if res["Type"] == "AWS::Lambda::Function"
    }
    paths = [
        ROOT / "packages" / package / "src"
        for package in ("backend", "api-auth", "model", "logging", "sample_api", "database", "agent")
    ]
    index = LogIndex(SourceIndex(paths))
    routes, products = inventory_inputs()
    return "\n".join(
        ["<!-- task docs:infra で生成 -->", "", *render(index, resources, names, routes, products), ""]
    )


def render(index, resources, names, routes, products):
    functions = [
        (names[key], key, res["Properties"].get("Handler", ""), res["Metadata"]["Tsugite"])
        for key, res in resources.items()
        if res["Type"] == "AWS::Lambda::Function"
    ]
    guarded = [
        res["Properties"]["RouteKey"].split(" ", 1)
        for res in resources.values()
        if res["Type"] == "AWS::ApiGatewayV2::Route" and "AuthorizerId" in res["Properties"]
    ]
    portal = "app.main.handler"
    access = "api_auth.authorizer.handler"
    sample = "sample_api.main.handler"
    wrapped = index.trace(["tsugite_logging.lambda_entry"])
    auth_sites = index.trace([access]) - wrapped
    api_sites = set()
    api_rows = []
    for (path, method), (title, roots, deployed) in sorted(routes.items()):
        sites = index.trace(roots)
        if deployed:
            api_sites.update(sites)
        authorized = deployed and any(
            verb in ("ANY", method)
            and (
                path == pattern
                or (pattern.endswith("/{proxy+}") and path.startswith(pattern.removesuffix("{proxy+}")))
            )
            for verb, pattern in guarded
        )
        api_rows.append(
            (
                f"{method} `{path}`",
                title,
                "本番" if deployed else "デモ限定",
                event_cell(sites),
                event_cell(auth_sites) if authorized else "—",
            )
        )
    sample_sites = set()
    product_rows = []
    for path, method, title, roots in sorted(products):
        sites = index.trace(roots)
        sample_sites.update(sites)
        product_rows.append((f"{method} `{path}`", title, event_cell(sites)))
    lambda_rows = []
    for name, key, handler, metadata in sorted(functions):
        target = f"component-{metadata['Component']}.md#r-{key.lower()}"
        sites = index.trace([handler])
        if handler == portal:
            sites |= api_sites | wrapped
        elif handler == sample:
            sites |= sample_sites
        status = (
            event_cell(sites) if sites or handler in index.source.functions else "リポジトリ外の実装"
        )
        lambda_rows.append((f"[{name}]({target})", metadata["Description"], f"`{handler}`", status))
    return [
        "# API・Lambda別の運用ログ",
        "",
        "[ポータルAPI](#portal) · [Lambda関数](#functions) · [商品API](#products) · [ログ項目と値域](../logging.md)",
        "",
        "イベント名に続くリンク先には出力条件と記録項目があります。表は条件分岐を含む出力候補です。"
        "CloudWatch Logsでは `event`、`method`、`route` で絞り込み、`request_id` または `trace_id` で同じ処理を追跡できます。",
        "",
        '<a id="portal"></a>',
        "",
        "## ポータルAPI",
        "",
        "APIに到達するとミドルウェアが応答を記録します。商品転送の認可はAPI Gatewayから先に実行され、拒否時は認可Lambdaで処理が終了します。依存ライブラリのログは関数別の表にまとめています。",
        "",
        *grid(
            [
                "メソッド・経路",
                "操作",
                "利用環境",
                "API内のイベント・出力箇所",
                "前段の認可イベント・出力箇所",
            ],
            api_rows,
        ),
        "",
        '<a id="functions"></a>',
        "",
        "## Lambda関数",
        "",
        "関数のリンク先で配備設定を確認できます。対象はアプリケーションが出力する構造化ログです。AWSランタイムとAPI Gatewayのアクセスログは別に記録されます。",
        "",
        *grid(["関数（Nameタグ）", "用途", "ハンドラー", "イベント・出力箇所"], lambda_rows),
        "",
        '<a id="products"></a>',
        "",
        "## 商品API",
        "",
        "Lambda経由の呼び出しでは、商品をマウントしたアプリのミドルウェアが応答を記録します。経路は環境のベースパスからの相対パスです。",
        "",
        *grid(["メソッド・経路", "操作", "イベント・出力箇所"], product_rows),
    ]


if __name__ == "__main__":
    from .infrastructure import TEMPLATE

    resources = json.loads(TEMPLATE.read_text(encoding="utf-8"))["Resources"]
    OUTPUT.write_text(document(resources), encoding="utf-8", newline="\n")
