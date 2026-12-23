"""認証情報の有効期間を設定する。"""

import json

from app.apis.consumer.keys import credential_assets
from app.apis.organization.directory import audit, federated_members, manages, roster
from app.core.catalog import record, right_id
from app.core.credential_policy import (
    approved_assets,
    approved_environments,
    minutes,
    operations,
    unit_bounds,
)
from app.core.diagnostics import asset_object
from app.core.member_profiles import directory_profiles
from app.core.offers import environment_lifetime
from app.core.scoped_operation_compat import actual_global_rule, update_legacy_guard
from app.core.scoped_release import require_scoped_write_release
from app.core.workspace import ancestry, private_project, units
from app.dependencies import DB, User
from app.outputs.credential_settings import CredentialOptions, Limit, OperationPolicy
from app.schemas.catalog.fields import Env
from app.schemas.credential_settings import Lifetime, LimitTarget, Permission
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select
from tsugite_db.models import Access, CredentialRule, ScopedOperationRule

router = APIRouter()


def members_for(db, projects, extra=()):
    people, known = roster(db)
    members = {}
    tree = units(db)
    for project in sorted(projects):
        for r in [
            *(row for row in known if row["unit_id"] == project),
            *federated_members(db, tree, project, known),
        ]:
            members[r["subject"]] = r["username"]
    for s in extra:
        members.setdefault(s, people.get(s, s))
    profiles = directory_profiles(db, members)
    return [
        {"subject": s, "username": n, "full_name": profiles[s].full_name if s in profiles else None}
        for s, n in sorted(members.items())
    ]


def owner(db, asset_id, actor):
    asset = record(db, asset_id)
    if asset.owner not in actor.owners:
        raise HTTPException(403)
    return asset


def subscribers(db, asset):
    grants = list(
        db.scalars(
            select(Access).where(Access.asset_id == asset.id, Access.status.in_(["approved", "pending"]))
        )
    )
    return members_for(db, {g.project for g in grants}, [g.subject for g in grants if g.subject])


def scoped_members(db, asset, project, environment):
    """指定環境に承認済みの共有利用権を持つ組織の現在の所属者だけを返す。"""
    grant = db.get(Access, right_id(asset.id, project, environment))
    if grant is None or grant.status != "approved" or grant.subject is not None:
        raise HTTPException(422, "承認済みの共有利用プロジェクトと環境を選んでください")
    return members_for(db, {project})


#: APIの利用者別操作権限を確認する
@router.get(
    "/apis/{key}/operation-policy",
    responses={**domain_errors(403), 200: {"model": OperationPolicy}},
)
def get_operations(
    #: カタログ掲載APIの識別子
    key: str,
    db: DB,
    actor: User,
    #: 共有利用に限定した運用の対象プロジェクト
    project: str | None = None,
    #: 共有利用に限定した運用の対象環境
    environment: Env | None = None,
):
    if (project is None) != (environment is None):
        raise HTTPException(422, "プロジェクトと環境の両方を指定してください")
    if project is not None and environment is not None:
        asset = owner(db, key, actor)
        members = scoped_members(db, asset, project, environment)
        subjects = {member["subject"] for member in members}
        rows = db.scalars(
            select(ScopedOperationRule).where(
                ScopedOperationRule.asset_id == key,
                ScopedOperationRule.project == project,
                ScopedOperationRule.environment == environment,
                ScopedOperationRule.subject.in_(subjects),
            )
        )
        return {
            "operations": operations(asset),
            "members": members,
            "permissions": {row.subject: json.loads(row.ops) for row in rows},
        }
    asset = record(db, key)
    prefix = "person/" + key + "/"
    configured = {
        r.id[len(prefix) :]: json.loads(actual.ops)
        for r in db.scalars(
            select(CredentialRule).where(
                CredentialRule.id.startswith(prefix), CredentialRule.ops.is_not(None)
            )
        )
        if (actual := actual_global_rule(db, key, r.id[len(prefix) :])) is not None
        and actual.ops is not None
    }
    return {
        "operations": operations(asset),
        "members": subscribers(db, asset),
        "permissions": configured,
        **(
            {
                "shared_scopes": [
                    {"project": project, "environment": environment}
                    for project, environment in db.execute(
                        select(Access.project, Access.environment)
                        .where(
                            Access.asset_id == key, Access.subject.is_(None), Access.status == "approved"
                        )
                        .distinct()
                        .order_by(Access.project, Access.environment)
                    )
                ]
            }
            if asset.owner in actor.owners
            else {}
        ),
    }


#: APIの利用者別操作権限を設定する
@router.put(
    "/apis/{key}/operation-policy",
    responses=domain_errors(403, 503),
    response_model=Permission,
    response_model_exclude_unset=True,
)
def set_operations(
    #: カタログ掲載APIの識別子
    key: str,
    data: Permission,
    request: Request,
    db: DB,
    actor: User,
):
    request.state.target_subject_id = data.subject
    asset = record(db, key)
    if data.operations is not None and not set(data.operations) <= set(operations(asset)):
        raise HTTPException(422, "仕様に含まれる操作を指定してください")
    if (data.project is None) != (data.environment is None):
        raise HTTPException(422, "プロジェクトと環境の両方を指定してください")
    if data.project is not None and data.environment is not None:
        owner(db, key, actor)
        if data.subject not in {
            member["subject"] for member in scoped_members(db, asset, data.project, data.environment)
        }:
            raise HTTPException(422, "対象の共有利用プロジェクトに所属する本人を選んでください")
        require_scoped_write_release()
        identity = (key, data.environment, data.project, data.subject)
        scoped = db.get(ScopedOperationRule, identity)
        if data.operations is None:
            if scoped is not None:
                db.delete(scoped)
        else:
            if scoped is None:
                scoped = ScopedOperationRule(
                    asset_id=key,
                    environment=data.environment,
                    project=data.project,
                    subject=data.subject,
                )
                db.add(scoped)
            scoped.ops = json.dumps(sorted(set(data.operations)))
        db.flush()
        update_legacy_guard(db, key, data.subject)
        audit(
            db,
            actor,
            request,
            "permission.save",
            asset.owner,
            f"{key} {data.project} {data.environment}",
        )
        db.commit()
        return data
    identity = "person/" + key + "/" + data.subject
    row = actual_global_rule(db, key, data.subject)
    if not row:
        if data.subject not in {r["subject"] for r in subscribers(db, asset)}:
            raise HTTPException(422, "申請元の利用者を選んでください")
        row = CredentialRule(id=identity)
        db.add(row)
    row.ops = None if data.operations is None else json.dumps(sorted(set(data.operations)))
    audit(
        db, actor, request, "permission.save", asset.owner, key + " " + data.subject + " " + str(row.ops)
    )
    db.commit()
    return {"subject": data.subject, "operations": data.operations}


def bound_resource(db, kind, key, actor):
    if kind == "apis":
        owner(db, key, actor)
        return "api/" + key, 60
    tree = units(db)
    if not manages(actor, tree, key):
        raise HTTPException(403)
    above = ancestry(tree, [tree[key].get("parent")])
    children = {k for k in tree if tree[k]["kind"] == "project" and key in ancestry(tree, [k])}
    assets = db.scalars(
        select(Access.asset_id)
        .where(Access.project.in_(children), Access.status == "approved")
        .distinct()
    )
    cap = min(
        [60]
        + [minutes(db, "unit/" + p) or 60 for p in above]
        + [minutes(db, "api/" + a) or 60 for a in assets]
    )
    return "unit/" + key, cap


#: API・組織単位のトークン有効期間上限を確認する
@router.get("/credential-limits/{kind}/{key}", responses={200: {"model": Limit}})
def get_limit(
    #: 上限の設定対象（API・組織）
    kind: LimitTarget,
    #: 上限を設定するAPIまたは組織の識別子
    key: str,
    db: DB,
    actor: User,
):
    identity, cap = bound_resource(db, kind, key, actor)
    return {"inherited_minutes": cap, "max_minutes": minutes(db, identity)}


#: API・組織単位のトークン有効期間上限を設定する
@router.put("/credential-limits/{kind}/{key}", responses={**domain_errors(403), 200: {"model": Limit}})
def set_limit(
    #: 上限の設定対象（API・組織）
    kind: LimitTarget,
    #: 上限を設定するAPIまたは組織の識別子
    key: str,
    data: Lifetime,
    request: Request,
    db: DB,
    actor: User,
):
    identity, cap = bound_resource(db, kind, key, actor)
    if data.max_minutes is not None and data.max_minutes > cap:
        raise HTTPException(422, f"上位の上限 {cap} 分を超えています")
    row = db.get(CredentialRule, identity)
    if not row:
        row = CredentialRule(id=identity)
        db.add(row)
    row.limit_minutes = data.max_minutes
    audit(db, actor, request, "lifetime.save", key, str(data.max_minutes))
    db.commit()
    return {"inherited_minutes": cap, "max_minutes": data.max_minutes}


#: 認証情報の発行時に選べる対象と上限を取得する
@router.get("/credentials/options", responses={200: {"model": CredentialOptions}})
def options(
    #: 利用プロジェクトの識別子
    project: str,
    actor: User,
    db: DB,
):
    if project not in actor.projects and project != private_project(actor.subject):
        raise HTTPException(403)
    rows = credential_assets(actor, db)
    bounds = unit_bounds(db, project, actor.departments)
    cap = min([60, *(r["minutes"] for r in bounds)])
    approved = approved_assets(db, project, actor.subject)
    ids = {"api/" + key for key in approved | {row.id for row in rows}}
    limits = dict(
        db.execute(
            select(CredentialRule.id, CredentialRule.limit_minutes).where(CredentialRule.id.in_(ids))
        ).all()
    )
    personal = approved_environments(db, project, actor.subject)
    shared = approved_environments(db, project, actor.subject, shared_only=True)
    assets = []
    for row in rows:
        targets = set(asset_object(row, "targets"))
        approved_targets = sorted(targets & personal.get(row.id, set()))
        scoped_cap = min(cap, limits.get("api/" + row.id) or 60)
        assets.append(
            {
                "id": row.id,
                "name": row.name,
                "operations": operations(row),
                "approved_environments": approved_targets,
                "shared_environments": sorted(targets & shared.get(row.id, set())),
                "max_minutes": scoped_cap,
                "environment_max_minutes": {
                    env: min(scoped_cap, environment_lifetime(row, env) or 60)
                    for env in approved_targets
                },
            }
        )
    return {
        "assets": assets,
        "members": members_for(db, {project}, [actor.subject]),
        "limits": bounds,
        "max_minutes": min([cap, *(limits.get("api/" + key) or 60 for key in approved)]),
        "may_manage": manages(actor, units(db), project),
    }
