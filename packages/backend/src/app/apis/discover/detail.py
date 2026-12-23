"""商品の詳細を取得する。"""

import json

from app.core.catalog import listing, record
from app.core.catalog_activity import capture
from app.core.credential_policy import individual, operations
from app.core.diagnostics import asset_object
from app.core.metadata import DEPARTMENT, PROJECT
from app.core.offers import configured, describe
from app.core.publication import publication_policy, review_progress, reviewer
from app.core.releases import history
from app.core.spec_yaml import dump_spec
from app.core.version_lifecycle import expired_at_snapshot
from app.core.workspace import (
    allowed_audience,
    ancestry,
    configured_projects,
    private_project,
    resolve_target,
    retired_units,
    units,
    workspace_targets,
)
from app.dependencies import DB, User
from app.schemas.catalog.listings import Detail, ProviderVersionStatus
from app.schemas.errors import domain_errors
from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import and_, func, select
from tsugite_db.models import (
    Access,
    Affiliation,
    Asset,
    Event,
    Member,
    MemberProfile,
    ScopedOperationRule,
    now,
)

router = APIRouter()


def effective_grant_record(tree, retired, configured, project, subject, account, affiliations):
    """判明した内部状態を使い、外部所属だけでは判定できない場合は未確認とする。"""

    def stopped(ids):
        return any(tree.get(key, {}).get("stopped") for key in ancestry(tree, ids))

    if project in retired or stopped({project}):
        return False
    if subject is None:
        # 共有レコードはプロジェクトに付与された権利。所属者の実行可否は別に判定する。
        return True if tree.get(project, {}).get("kind") == PROJECT else None
    if account is not None and account.deleted:
        return False
    departments = {
        key
        for key, active in affiliations.items()
        if active and tree.get(key, {}).get("kind") == DEPARTMENT
    }
    if stopped(departments):
        return False
    if project == private_project(subject):
        return True if account is not None else None
    if tree.get(project, {}).get("kind") != PROJECT:
        return None
    if project in affiliations:
        return affiliations[project]
    if account and account.project and account.project not in configured:
        if project == retired.get(account.project, account.project):
            return True
    # Cognito などが管理する所属を、DBに存在しないだけで無効とは判定しない。
    return None


def provider_version_status(db, asset, environments, counts):
    """件数は利用権レコードであり、個人の実行や移行を意味しない。"""
    as_of = now()
    rules = asset_object(asset, "targets")
    retirements = json.loads(asset.retirements or "{}")
    bindings = workspace_targets(db)
    tree = units(db)
    groups = {env: [] for env in environments}
    for env, project, subject in db.execute(
        select(Access.environment, Access.project, Access.subject).where(
            Access.asset_id == asset.id, Access.status == "approved"
        )
    ):
        if env in groups:
            groups[env].append((project, subject))
    subjects = {subject for grants in groups.values() for _, subject in grants if subject is not None}
    accounts = {}
    member_affiliations: dict[str, dict[str, bool]] = {}
    if subjects:
        accounts = {
            row.subject: row for row in db.scalars(select(Member).where(Member.subject.in_(subjects)))
        }
        for row in db.scalars(select(Affiliation).where(Affiliation.subject.in_(subjects))):
            member_affiliations.setdefault(row.subject, {})[row.unit_id] = row.active
    successor_ids = {retirements[env]["successor"] for env in environments if retirements.get(env)}
    successors = {}
    if successor_ids:
        successors = {
            row.id: row for row in db.scalars(select(Asset).where(Asset.id.in_(successor_ids)))
        }
    retired = retired_units(db)
    configured = configured_projects()
    classified = {}
    result = {}
    for env in environments:
        expired = expired_at_snapshot(asset, env, at=as_of)
        target = resolve_target(bindings, rules.get(env), asset.owner, env)
        approved = counts.get(env, {}).get("approved", 0)
        if expired or asset.suspended or not approved:
            retained = 0
        elif not target:
            retained = None
        else:
            statuses = []
            for project, subject in groups[env]:
                key = (project, subject)
                if key not in classified:
                    classified[key] = effective_grant_record(
                        tree,
                        retired,
                        configured,
                        project,
                        subject,
                        accounts.get(subject),
                        member_affiliations.get(subject, {}),
                    )
                statuses.append(classified[key])
            retained = None if None in statuses else statuses.count(True)
        window = retirements.get(env)
        successor = successors.get(window["successor"]) if window else None
        published = None
        successor_id = None
        if (
            successor is not None
            and successor.owner == asset.owner
            and successor.version_root == asset.version_root
            and successor.id != asset.id
        ):
            published = (
                bool(successor.published and successor.removed_at is None)
                and not successor.suspended
                and not expired_at_snapshot(successor, env, at=as_of)
                and bool(
                    resolve_target(
                        bindings, asset_object(successor, "targets").get(env), asset.owner, env
                    )
                )
            )
            successor_id = successor.id if successor.removed_at is None else None
        result[env] = ProviderVersionStatus(
            as_of=as_of,
            approved_records=approved,
            effective_records=retained,
            deadline_reached=expired,
            accepting_requests=bool(asset.published and env in rules),
            successor=successor_id,
            successor_published=published,
        )
    return result


#: APIの詳細と公開仕様を取得する
@router.get(
    "/apis/{key}", responses=domain_errors(403, 404, 503), response_model=Detail, operation_id="detail"
)
def detail(
    #: カタログ掲載APIの識別子
    key: str,
    request: Request,
    actor: User,
    db: DB,
):
    a = record(db, key)
    grant = db.scalar(
        select(Access.id)
        .where(
            Access.asset_id == key,
            (
                (Access.subject.is_(None) & Access.project.in_(actor.projects))
                | (Access.subject == actor.subject)
            ),
            Access.status == "approved",
        )
        .limit(1)
    )
    can_review = reviewer(a, actor)
    if not can_review and not allowed_audience(a, actor):
        raise HTTPException(404)
    if not a.published and a.owner not in actor.owners and not grant and not can_review:
        raise HTTPException(404)
    contact = db.get(Member, a.responsible) if a.responsible else None
    profile = db.get(MemberProfile, a.responsible) if contact else None
    summary = listing(a)
    pending = json.loads(a.publication_request) if a.publication_request else {}
    steps = []
    outcome = None
    reason = ""
    next_flow = None
    if a.owner in actor.owners and not a.published:
        if a.publication_request:
            steps = pending.get("steps", [])
            if not steps:
                # 旧形式の申請も提出時の監査記録から元の順番を復元する。
                submitted = db.scalar(
                    select(Event.detail)
                    .where(Event.asset_id == key, Event.action == "publication.submit")
                    .order_by(Event.at.desc(), Event.id.desc())
                    .limit(1)
                )
                remaining = pending["remaining"]
                original = submitted.split(" → ") if submitted else []
                if original[-len(remaining) :] == remaining:
                    steps = original
                    summary.publication_total = len(original)
                    summary.publication_position = len(original) - len(remaining) + 1
        else:
            rules = publication_policy(db)
            steps = [] if rules.flow else rules.steps
            last = db.execute(
                select(Event.action, Event.detail)
                .where(
                    Event.asset_id == key,
                    Event.action.in_(
                        ("edit", "unpublish", "publication.reject", "publication.withdraw")
                    ),
                )
                .order_by(Event.at.desc(), Event.id.desc())
                .limit(1)
            ).first()
            if last and last.action == "publication.reject":
                outcome = "rejected"
                reason = last.detail.partition(" ")[2]
            elif last and last.action == "publication.withdraw":
                outcome = "withdrawn"
            if outcome:
                next_flow = rules.flow
    counts: dict[str, dict[str, int]] = {}
    if a.owner in actor.owners:
        groups = (
            select(Access.environment, Access.status, func.count())
            .where(Access.asset_id == a.id, Access.status.in_(("pending", "approved")))
            .group_by(Access.environment, Access.status)
        )
        for env, status, count in db.execute(groups):
            counts.setdefault(env, {})[status] = count
    version_status = (
        provider_version_status(db, a, summary.environments, counts)
        if a.owner in actor.owners and a.version_root
        else None
    )
    global_ops = individual(db, key, actor.subject)
    allowed = set(operations(a)) if global_ops is None else set(global_ops)
    scoped_ops = [
        {
            "project": rule.project,
            "environment": rule.environment,
            "operations": sorted(allowed.intersection(json.loads(rule.ops))),
        }
        for rule in db.scalars(
            select(ScopedOperationRule)
            .join(
                Access,
                and_(
                    Access.asset_id == ScopedOperationRule.asset_id,
                    Access.project == ScopedOperationRule.project,
                    Access.environment == ScopedOperationRule.environment,
                ),
            )
            .where(
                ScopedOperationRule.asset_id == key,
                ScopedOperationRule.subject == actor.subject,
                ScopedOperationRule.project.in_(actor.projects),
                Access.status == "approved",
                Access.subject.is_(None),
            )
            .order_by(ScopedOperationRule.project, ScopedOperationRule.environment)
        )
    ]
    result = Detail(
        provider_version_status=version_status,
        **(review_progress(pending, actor, a.owner) if can_review or a.owner in actor.owners else {}),
        access_counts=counts,
        responsible_label=(profile.full_name if profile else None)
        or (contact.username if contact else a.responsible)
        or a.owner,
        **summary.model_dump(),
        publication_steps=steps,
        publication_next_flow=next_flow,
        publication_outcome=outcome,
        publication_reason=reason,
        can_review_publication=can_review,
        publication_guidelines=json.loads(a.publication_request)["guidelines"]
        if a.publication_request
        else "",
        version_root=a.version_root,
        retirements=json.loads(a.retirements or "{}"),
        suspended=bool(a.suspended),
        spec=(spec := asset_object(a, "spec")),
        yaml_text=dump_spec(spec) if a.spec.lstrip().startswith("{") else a.spec,
        offers={
            env: describe(rule, a.revision, a.owner in actor.owners)
            for env, rule in configured(a).items()
        },
        release_note=a.release_note or "",
        releases=history(db, a),
        allowed_operations=global_ops,
        scoped_allowed_operations=scoped_ops,
        base_path=a.base_path or "",
        bindings=asset_object(a, "targets") if a.owner in actor.owners else {},
    )
    if request.headers.get("x-tsugite-screen") == "api":
        capture(db, actor, "view", [key])
    return result
