"""APIの経路と配備ハンドラーに対応するログの種類を検証する。"""

import ast

from packages.tools.design.log_inventory import document, event_names


def test_route_and_lambda_log_inventory():
    """認可・アクセス・非同期処理・モデル・DB移行のイベントが正しい出力元に対応する。"""
    handlers = {
        "Api": "app.main.handler",
        "Access": "api_auth.authorizer.handler",
        "Worker": "app.core.chat_jobs.handler",
        "Decision": "decision.handler",
        "Migration": "app.migrate.handler",
        "Sample": "sample_api.main.handler",
        "Provider": "framework.onEvent",
    }
    resources = {
        name: {
            "Type": "AWS::Lambda::Function",
            "Properties": {"Handler": handler},
            "Metadata": {"Tsugite": {"Name": name, "Component": "Runtime", "Description": name}},
        }
        for name, handler in handlers.items()
    }
    resources["Api"]["Properties"]["Environment"] = {"Variables": {"CHAT_WORKER": "worker"}}
    resources["Gate"] = {
        "Type": "AWS::ApiGatewayV2::Authorizer",
        "Properties": {"AuthorizerType": "REQUEST"},
    }
    resources["Guarded"] = {
        "Type": "AWS::ApiGatewayV2::Route",
        "Properties": {"RouteKey": "ANY /api/invoke/{proxy+}", "AuthorizerId": {"Ref": "Gate"}},
    }
    page = document(resources)

    def row(prefix):
        return next(line for line in page.splitlines() if line.startswith("| " + prefix))

    assert "http.access" in row("GET `/api/health`")
    assert "invoke.authorization" not in row("GET `/api/health`")
    assert "invoke.authorization" in row("GET `/api/invoke/")
    assert "デモ限定" in row("POST `/api/demo/")
    assert "chat.worker_error" in row("[Worker]") and "chat.agent" not in row("[Api]")
    assert "chat.model_unavailable" not in row("[Api]")
    assert "配備構成以外" in row("POST `/api/chat`")
    assert "status=403" in page and "source='model'" in page
    assert "schema.migration_failed" in row("[Migration]")
    assert "model.failure" in row("[Decision]") and "model.complete" in row("[Decision]")
    assert "dependency.log" in row("[Sample]") and "http.access" in row("GET `/warehouse-stock/items`")
    assert "リポジトリ外" in row("[Provider]")
    assert event_names(ast.Name(id="event", ctx=ast.Load())) == {"実行時の値: event"}
