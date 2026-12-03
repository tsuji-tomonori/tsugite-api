"""主経路の登録時に認可定義を照合し、ハンドラーの実行前に権限を確認する。"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.routing import APIRoute, iter_route_contexts

from app.authorization.policy import API_ACTIONS, allowed
from app.core.catalog import record
from app.dependencies import DB, User

SESSION_ROUTES = {
    "GET /api/health",
    "GET /api/config",
    "POST /api/demo/{persona}",
    "POST /api/auth/session",
    "DELETE /api/auth/session",
    "POST /api/auth/token",
    "POST /api/credentials/{key_id}/token-exchange",
}
INVOCATION = "/api/invoke/{key}/{environment}/{project}/{tail:path}"


def portal_access(request: Request, actor: User, db: DB) -> None:
    key = (id(request.scope["route"]), request.method)
    action = request.app.state.cedar_actions.get(key)
    owner = ""
    if action == "asset_owner":
        request.state.asset = record(db, request.path_params["key"])
        owner = request.state.asset.owner
    if not action or not allowed(actor, action, owner):
        detail = {
            "admin": "管理者の権限が必要です",
            "provider": "提供プロジェクトの権限が必要です",
        }.get(action, "この操作を行う権限がありません")
        raise HTTPException(403, detail)


def bind_routes(app: FastAPI) -> None:
    actions = {}
    bound = set()
    for route in iter_route_contexts(app.routes):
        original = route.original_route
        if not isinstance(original, APIRoute):
            continue
        guarded = any(dependency.call is portal_access for dependency in route.dependant.dependencies)
        if not route.methods:
            raise ValueError(f"HTTPメソッドが設定されていません: {route.path}")
        for method in route.methods:
            key = f"{method} {route.path}"
            if key in SESSION_ROUTES or (
                route.path == INVOCATION and method in {"GET", "POST", "PUT", "PATCH", "DELETE"}
            ):
                if guarded:
                    raise ValueError(f"専用認証の経路にポータル認可が設定されています: {key}")
                continue
            if not guarded or key not in API_ACTIONS or key in bound:
                raise ValueError(f"APIの認可定義を確認してください: {key}")
            bound.add(key)
            actions[id(original), method] = API_ACTIONS[key]
    if unused := API_ACTIONS.keys() - bound:
        raise ValueError(f"認可定義に対応するAPIがありません: {sorted(unused)}")
    app.state.cedar_actions = actions
