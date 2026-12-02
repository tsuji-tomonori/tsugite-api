"""ログイン情報から利用者と操作権限を特定する。"""

import secrets
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Annotated
from uuid import uuid4

import jwt
from app.core.admin_roles import assigned_admins
from app.core.config import local_demo, settings
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session
from tsugite_db.models import Member
from tsugite_db.session import session
from tsugite_logging import bind_identity, session_id

bearer = HTTPBearer(auto_error=False)
_demo_key = secrets.token_bytes(48)
DEMO_GROUPS = {
    "provider": ["own-supply"],
    "consumer": ["use-finance"],
    "auditor": ["audit"],
    "admin": ["admin"],
}


@dataclass(frozen=True)
class Actor:
    subject: str
    projects: frozenset[str]
    owners: frozenset[str]
    auditor: bool
    machine: bool
    admin: bool = False
    departments: frozenset[str] = frozenset()
    leads: frozenset[str] = frozenset()
    titles: frozenset[str] = frozenset()
    key_id: str = ""
    key_shared: bool = False
    issued: int = 0
    expires: int = 0
    base_projects: frozenset[str] = frozenset()
    generation: int = 0
    metadata: dict[str, frozenset[str]] = field(default_factory=dict, hash=False)
    trace_id: str = ""
    metadata_leads: frozenset[str] = frozenset()


@lru_cache
def keyset(issuer: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(issuer + "/.well-known/jwks.json", timeout=4)


def demo_token(persona: str, db: Session | None = None) -> str:
    from time import time

    groups = DEMO_GROUPS.get(persona)
    if local_demo() and groups is None and db is not None:
        from sqlalchemy import select

        member = db.scalar(select(Member).where(Member.username == persona, Member.deleted.is_(False)))
        if member:
            persona = member.subject
            groups = ["use-" + member.project]
    if not local_demo() or groups is None:
        raise HTTPException(404)
    return jwt.encode(
        {
            "origin_jti": str(uuid4()),
            "sub": persona,
            "iat": int(time()),
            "exp": int(time()) + 3600,
            "groups": groups,
        },
        _demo_key,
        algorithm="HS256",
    )


def identify(token: str) -> Actor:
    cfg = settings()
    try:
        if local_demo():
            claims = jwt.decode(
                token, _demo_key, algorithms=["HS256"], options={"require": ["exp", "sub"]}
            )
            groups = claims["groups"]
        else:
            issuer = cfg["issuer"]
            claims = jwt.decode(
                token,
                keyset(issuer).get_signing_key_from_jwt(token).key,
                algorithms=["RS256"],
                issuer=issuer,
                options={"verify_aud": False, "require": ["exp", "iss", "sub", "client_id"]},
            )
            if claims.get("token_use") != "access":
                raise ValueError("token_use")
            client = claims["client_id"]
            project = {m["client"]: m["project"] for m in cfg.get("machine_projects", [])}.get(client)
            if project and "hub/invoke" in claims.get("scope", "").split():
                trace_id = session_id(claims, token)
                bind_identity(trace_id, client)
                return Actor(
                    client,
                    frozenset([project]),
                    frozenset(),
                    False,
                    True,
                    trace_id=trace_id,
                    issued=int(claims.get("iat", 0)),
                    expires=int(claims["exp"]),
                )
            if client != cfg["portal_client"]:
                raise ValueError("client")
            groups = claims.get("cognito:groups", [])
        owners = frozenset(g[4:] for g in groups if g.startswith("own-"))
        projects = frozenset(g[4:] for g in groups if g.startswith("use-")) | owners
        trace_id = session_id(claims, token)
        bind_identity(trace_id, claims["sub"])
        return Actor(
            claims["sub"],
            projects,
            owners,
            "audit" in groups,
            False,
            "admin" in groups,
            issued=int(claims.get("iat", 0)),
            expires=int(claims["exp"]),
            trace_id=trace_id,
            base_projects=projects,
        )
    except jwt.exceptions.PyJWKClientConnectionError as exc:
        raise HTTPException(503, "認証サービスに接続できませんでした") from exc
    except (ValueError, KeyError, jwt.PyJWTError) as exc:
        raise HTTPException(401, "認証情報を確認してください") from exc


def identify_session(db, token):
    actor = identify(token)
    if not actor.machine and (admins := assigned_admins(db)) is not None:
        return replace(actor, admin=actor.subject in admins)
    return actor


def check_member(db, actor):
    if not actor.machine:
        member = db.get(Member, actor.subject)
        if member and member.deleted:
            raise HTTPException(403, "削除済みの利用者です")


def current(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(session)],
) -> Actor:
    if credentials is None:
        raise HTTPException(401, "ログインしてください")
    actor = identify_session(db, credentials.credentials)
    if not actor.machine:
        from app.core.browser_session import require_binding

        require_binding(request, credentials.credentials)
    request.state.trace_id = actor.trace_id
    request.state.actor_id = actor.subject
    check_member(db, actor)
    from app.core.workspace import populate

    return populate(db, actor)


def human(actor: Annotated[Actor, Depends(current)]) -> Actor:
    if actor.machine:
        raise HTTPException(403, "ポータルは利用者専用です")
    return actor
