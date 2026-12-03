"""主経路の登録時に認可定義を照合し、ハンドラーの実行前に権限を確認する。"""

from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute, iter_route_contexts
from pydantic import ValidationError

from app.authorization.policy import API_ACTIONS, allowed
from app.core.catalog import record
from app.core.catalog_activity import interest_scopes
from app.core.workspace import units
from app.dependencies import DB, User
from app.schemas.catalog.publication import FlowTrial
from app.schemas.catalog.registration import NewListing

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


def required_action(request: Request) -> str:
    key = id(request.scope["route"]), request.method
    return request.app.state.cedar_actions[key]


async def submitted_scope(
    request: Request, action: Annotated[str, Depends(required_action)]
) -> tuple[str, bool]:
    """入力に認可対象を持つ操作では、API契約と同じ型で対象を取り出す。"""
    try:
        if action == "register":
            return NewListing.model_validate_json(await request.body()).owner, False
        if action == "review_trial":
            data = FlowTrial.model_validate_json(await request.body())
            return data.owner, data.publication
    except ValidationError as exc:
        errors = [{**e, "loc": ("body", *e["loc"])} for e in exc.errors()]
        raise RequestValidationError(errors) from exc
    return "", False


def portal_access(
    request: Request,
    actor: User,
    db: DB,
    action: Annotated[str, Depends(required_action)],
    submitted: Annotated[tuple[str, bool], Depends(submitted_scope)],
) -> None:
    owner, publication = submitted
    if action == "asset_owner":
        request.state.asset = record(db, request.path_params["key"])
        owner = request.state.asset.owner
    interest = action == "interest" and bool(interest_scopes(actor, units(db)))
    if not allowed(actor, action, owner, publication=publication, interest=interest):
        detail = {
            "admin": "管理者の権限が必要です",
            "register": "提供プロジェクトの権限が必要です",
            "interest": "この範囲の商品利用状況を閲覧する権限がありません",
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
