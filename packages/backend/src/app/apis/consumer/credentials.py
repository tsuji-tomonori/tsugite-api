"""認証情報の発行・更新を受け付ける。"""

import hashlib
import hmac
import json
import secrets
from urllib.parse import parse_qsl

from app.apis.consumer.credential_settings import members_for
from app.apis.consumer.keys import credential_assets, metadata
from app.apis.organization.directory import audit, manages
from app.core import credential_policy as policy
from app.core.access_token import encode, machine_actor, may_use
from app.core.auth import check_member, identify_session
from app.core.browser_session import require_binding
from app.core.scoped_release import require_scoped_write_release
from app.core.workspace import populate, private_project, stopped, units
from app.dependencies import DB, User
from app.outputs.errors import ErrorDetail
from app.outputs.tokens import (
    ClientCredential,
    ExchangedToken,
    IssuedBearer,
    IssuedClient,
    Token,
    TokenExchangeError,
)
from app.schemas.credentials import Exchange, Issue
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from tsugite_db.models import CredentialLease, PortalKey, new_id

router = APIRouter()
token_router = APIRouter()


def secret_for(key):
    secret = "tsc_" + secrets.token_urlsafe(48)
    key.digest = hashlib.sha256(secret.encode()).hexdigest()
    return secret


def unavailable():
    return HTTPException(401, "認証情報が無効です")


def scoped_lifetime_cap(db, project, departments, assets, environments):
    """環境指定のある認証情報だけに、各商品が選んだ環境の最短上限を適用する。"""
    if environments is None:
        return policy.effective(db, project, departments, assets)
    by_environment = {}
    for asset_id, environment in environments.items():
        by_environment.setdefault(environment, []).append(asset_id)
    return min(
        policy.effective(db, project, departments, selected, environment=environment)
        for environment, selected in by_environment.items()
    )


def mint(db, key, actor, session_channel):
    if not may_use(key, actor) or stopped(db, actor, key.project):
        raise HTTPException(403, "この認証情報を利用できません")
    if (
        session_channel == "portal"
        and key.mode == "system"
        and not manages(actor, units(db), key.project)
    ):
        raise HTTPException(403, "システム認証の管理権限が必要です")
    conf = json.loads(key.config)
    selected, environments = policy.stored_scope(key)
    scopes = selected or policy.approved_assets(db, key.project, actor.subject)
    cap = scoped_lifetime_cap(db, key.project, actor.departments, scopes, environments)
    limit = min(conf["ttl_minutes"], cap) * 60
    now = policy.clock()
    end = min(now + limit, actor.expires or now + limit)
    if end <= now:
        raise unavailable()
    refresh_at = min(now + conf["refresh_minutes"] * 60, end)
    issued = now
    nonce = new_id()
    if session_channel or not actor.machine:
        slot = hashlib.sha256(json.dumps([session_channel, key.id, actor.subject]).encode()).hexdigest()
        lease = db.get(CredentialLease, slot)
        if (
            lease
            and lease.generation == key.revision
            and now < min(lease.refresh_at, lease.issued + limit, lease.expires, end)
        ):
            issued, nonce = lease.issued, lease.nonce
            end = min(lease.expires, issued + limit, end)
            refresh_at = min(lease.refresh_at, end)
        else:
            if not lease:
                lease = CredentialLease(id=slot)
                db.add(lease)
            lease.generation, lease.nonce, lease.issued, lease.refresh_at, lease.expires = (
                key.revision,
                nonce,
                issued,
                refresh_at,
                end,
            )
    token = encode(
        {
            "client": key.id,
            "gen": key.revision,
            "sub": actor.subject,
            "base": sorted(actor.base_projects & {key.project}),
            "service": actor.machine,
            "iat": issued,
            "exp": end,
            "jti": nonce,
            "origin_jti": actor.trace_id or nonce,
        }
    )
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": end - now,
        "refresh_after": max(0, refresh_at - now),
        "expires_at": end,
        "refresh_at": refresh_at,
    }


#: 利用条件を指定して認証情報を発行する
@router.post(
    "/credentials",
    status_code=201,
    responses={**domain_errors(403, 503), 201: {"model": IssuedBearer | IssuedClient}},
)
def issue(data: Issue, actor: User, db: DB, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    if data.project not in actor.projects and not (
        data.project == private_project(actor.subject) and data.kind == "personal"
    ):
        raise HTTPException(403)
    if data.mode == "system" and (
        data.kind != "shared" or data.users or not manages(actor, units(db), data.project)
    ):
        raise HTTPException(403, "システム認証はプロジェクト管理者が共有として発行してください")
    refresh = data.refresh_minutes or max(1, data.ttl_minutes * 3 // 4)
    if refresh > data.ttl_minutes:
        raise HTTPException(422, "更新開始を有効期間内で選んでください")
    rows = {a.id: a for a in credential_assets(actor, db)}
    visible = set(rows)
    selected = set(data.api_ids)
    if not selected <= visible or not set(data.operations) <= (selected or visible):
        raise HTTPException(422, "対象APIを確認してください")
    if data.users and (
        data.kind == "personal"
        and set(data.users) != {actor.subject}
        or not set(data.users)
        <= {r["subject"] for r in members_for(db, {data.project}, [actor.subject])}
    ):
        raise HTTPException(422, "対象利用者を確認してください")
    for aid, ops in data.operations.items():
        if not set(ops) <= set(policy.operations(rows[aid])):
            raise HTTPException(422, "OpenAPIで定義された操作を選んでください")
    scoped = policy.selected_environments(db, data, actor, rows)
    if scoped is not None:
        require_scoped_write_release()
    cap = scoped_lifetime_cap(
        db,
        data.project,
        actor.departments,
        selected or policy.approved_assets(db, data.project, actor.subject),
        scoped,
    )
    if data.ttl_minutes > cap:
        raise HTTPException(422, f"有効期間の上限は {cap} 分です")
    conf = data.model_dump(include={"ttl_minutes", "refresh_minutes", "operations", "users"})
    conf["refresh_minutes"] = refresh
    if scoped is not None:
        conf["environments"] = scoped
    key = PortalKey(
        id=new_id(),
        project=data.project,
        kind=data.kind,
        name=data.name,
        creator=actor.subject,
        mode=data.mode,
        config=json.dumps(conf),
        created=policy.clock(),
        scopes=json.dumps([policy.ENVIRONMENT_SCOPE_V1] if scoped is not None else sorted(selected)),
        digest="",
    )
    secret = secret_for(key) if data.mode != "bearer" else None
    db.add(key)
    db.flush()
    extra = {"client_id": key.id, "client_secret": secret} if secret else mint(db, key, actor, "portal")
    audit(db, actor, request, "credential.issue", key.project, key.id + " " + data.mode)
    db.commit()
    return {**metadata(key), **extra}


#: ポータルから短期アクセストークンを取得する
@router.post("/credentials/{key_id}/token", responses={**domain_errors(401), 200: {"model": Token}})
def portal_token(
    #: 認証情報の識別子
    key_id: str,
    actor: User,
    db: DB,
    request: Request,
    response: Response,
):
    response.headers["Cache-Control"] = "no-store"
    key = db.get(PortalKey, key_id)
    if not key or not key.mode or key.revoked:
        raise unavailable()
    result = mint(db, key, actor, "portal")
    audit(db, actor, request, "token.portal", key.project, key.id)
    db.commit()
    return result


ACCESS_TOKEN_TYPE = "urn:ietf:params:oauth:token-type:access_token"
TOKEN_EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"


#: 利用者のログイン情報を選択した認証情報の短期トークンに交換する
@token_router.post(
    "/credentials/{key_id}/token-exchange",
    responses={
        401: {"model": TokenExchangeError},
        403: {"model": TokenExchangeError | ErrorDetail},
        200: {"model": ExchangedToken},
        400: {
            "model": TokenExchangeError,
            "description": "交換方式が未対応、またはフォームの入力内容が不正です。",
        },
    },
    openapi_extra={
        "x-design-auth": "ログイン時に発行したブラウザーCookieと、フォームのsubject_tokenに指定した同じ画面用アクセストークンを照合して交換します。",
        "requestBody": {
            "required": True,
            "content": {
                "application/x-www-form-urlencoded": {
                    "schema": {
                        "type": "object",
                        "required": ["grant_type", "subject_token_type", "subject_token"],
                        "properties": {
                            "grant_type": {
                                "title": "トークン交換方式",
                                "type": "string",
                                "enum": [TOKEN_EXCHANGE],
                            },
                            "subject_token_type": {
                                "title": "交換元のトークン種別",
                                "type": "string",
                                "enum": [ACCESS_TOKEN_TYPE],
                            },
                            "subject_token": {
                                "title": "利用者のアクセストークン",
                                "type": "string",
                                "format": "password",
                            },
                            "requested_token_type": {
                                "title": "希望するトークン種別",
                                "type": "string",
                                "enum": [ACCESS_TOKEN_TYPE],
                            },
                        },
                    }
                }
            },
        },
    },
)
async def oauth_exchange(
    #: ポータルで選択した認証情報の識別子
    key_id: str,
    request: Request,
    db: DB,
    response: Response,
):
    cache = {"Cache-Control": "no-store", "Pragma": "no-cache"}

    def error(code, description, status=400):
        return JSONResponse({"error": code, "error_description": description}, status, headers=cache)

    if (
        request.headers.get("content-type", "").partition(";")[0].lower()
        != "application/x-www-form-urlencoded"
    ):
        return error("invalid_request", "フォーム形式で送信してください")
    try:
        pairs = parse_qsl((await request.body()).decode(), strict_parsing=True, max_num_fields=8)
    except ValueError:
        return error("invalid_request", "交換パラメータが不正です")
    form = dict(pairs)
    if len(form) != len(pairs) or form.keys() - {
        "grant_type",
        "subject_token_type",
        "subject_token",
        "requested_token_type",
    }:
        return error("invalid_request", "未対応または重複したパラメータです")
    if form.get("grant_type") != TOKEN_EXCHANGE:
        return error("unsupported_grant_type", "トークン交換を指定してください")
    if (
        form.get("subject_token_type") != ACCESS_TOKEN_TYPE
        or form.get("requested_token_type", ACCESS_TOKEN_TYPE) != ACCESS_TOKEN_TYPE
        or not form.get("subject_token")
    ):
        return error("invalid_request", "利用者のアクセストークンが必要です")
    try:
        require_binding(request, form["subject_token"])
        actor = populate(db, identify_session(db, form["subject_token"]))
        request.state.trace_id = actor.trace_id
        request.state.actor_id = actor.subject
        check_member(db, actor)
        if actor.machine:
            raise unavailable()
        issued = portal_token(key_id, actor, db, request, response)
    except HTTPException as exc:
        if exc.status_code >= 500:
            raise
        return error("invalid_grant", "利用者または認証情報を確認してください", exc.status_code)
    response.headers.update(cache)
    return {**issued, "issued_token_type": ACCESS_TOKEN_TYPE}


#: クライアント認証情報をアクセストークンに交換する
@token_router.post(
    "/auth/token",
    responses={**domain_errors(400, 401), 200: {"model": Token}},
    openapi_extra={
        "x-design-auth": "ボディのclient_id・client_secretが必須。appでは本人のAuthorization: Bearerが必須。systemではAuthorizationを送信すると400。"
    },
)
def exchange(data: Exchange, db: DB, request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    key = db.get(PortalKey, data.client_id)
    digest = hashlib.sha256(data.client_secret.get_secret_value().encode()).hexdigest()
    if (
        not key
        or key.revoked
        or key.mode not in ("app", "system")
        or not hmac.compare_digest(key.digest, digest)
    ):
        raise unavailable()
    if key.mode == "app":
        scheme, _, access = request.headers.get("authorization", "").partition(" ")
        if scheme.lower() != "bearer" or not access:
            raise unavailable()
        actor = populate(db, identify_session(db, access))
        request.state.trace_id = actor.trace_id
        request.state.actor_id = actor.subject
        check_member(db, actor)
        if actor.machine:
            raise unavailable()
    else:
        if request.headers.get("authorization"):
            raise HTTPException(400, "システム認証には利用者トークンを指定しません")
        actor = machine_actor(db, key)
        request.state.trace_id = actor.trace_id
        request.state.actor_id = actor.subject
    result = mint(db, key, actor, "app" if key.mode == "app" else "")
    audit(db, actor, request, "token.exchange", key.project, key.id)
    db.commit()
    return result


#: クライアントシークレットを再発行する
@router.post(
    "/credentials/{key_id}/rotate",
    responses={**domain_errors(404), 200: {"model": ClientCredential}},
)
def rotate(
    #: 認証情報の識別子
    key_id: str,
    actor: User,
    db: DB,
    request: Request,
    response: Response,
):
    response.headers["Cache-Control"] = "no-store"
    key = db.get(PortalKey, key_id)
    if not key or key.revoked or key.mode not in ("system", "app"):
        raise HTTPException(404)
    if not (
        manages(actor, units(db), key.project)
        or (key.mode == "app" and key.creator == actor.subject and may_use(key, actor))
    ):
        raise HTTPException(403)
    secret = secret_for(key)
    audit(db, actor, request, "credential.rotate", key.project, key.id)
    db.commit()
    return {"client_id": key.id, "client_secret": secret}
