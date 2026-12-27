"""部署・プロジェクトの廃止と移管。関連データと監査記録は同じトランザクションで確定する。"""

import json

from app.apis.organization.directory import audit, roster, save_tree
from app.apis.organization.unit_summaries import summaries
from app.core.catalog import right_id
from app.core.provider_inquiry_assignments import revoke_for_asset
from app.core.scoped_operation_compat import update_legacy_guard
from app.core.workspace import ancestry, configured_projects, project_ids, retired_units, units
from app.dependencies import DB, User
from app.outputs.workspace import Removed, UnitTransferResult
from app.schemas.errors import domain_errors
from app.schemas.unit_lifecycle import LifecyclePreview, Transfer
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import insert, select
from tsugite_db.models import (
    Access,
    Affiliation,
    AlertRule,
    Asset,
    CredentialRule,
    DirectoryTree,
    PortalKey,
    ScopedOperationRule,
)

router = APIRouter()


def conflict(message):
    raise HTTPException(409, message)


def replace_ids(values, source, target):
    return list(dict.fromkeys(target if value == source else value for value in values))


def move_record(db, row, identity, **changes):
    if existing_destination(db, row, identity):
        conflict("移管先に同じ設定があります。重複を解消してください")
    # Aurora DSQLでは主キーをUPDATEできないため、同じトランザクションで置換する。
    values = {col.key: getattr(row, col.key) for col in row.__table__.columns}
    values.update(changes)
    # ORMの新規登録は版を1に戻す。承認根拠が参照する版も含め、移管元の値をそのまま挿入する。
    db.execute(insert(type(row)).values(**values))
    db.delete(row)


def missing_destination(dependency):
    return dependency + "があります。移管先を選択してください"


def require_destination(target, dependency):
    if not target:
        conflict(missing_destination(dependency))


POLICY_FIELDS = ("projects", "departments", "auto_departments", "delegates", "metadata_values")


def review_references(config, source):
    """承認経路について、既存の確定処理が置き換える参照だけを順に列挙する。"""
    tokens = {"unit/" + source, "member/" + source}
    for field in ("steps", "remaining"):
        if any(step in tokens for step in config.get(field, [])):
            yield config, field, "承認経路"
    for node in config.get("flow") or []:
        if node["reviewer"] in tokens:
            yield node, "reviewer", "承認経路"
        condition = node.get("when")
        if (
            condition
            and condition["field"] in {"project", "department"}
            and condition["value"] == source
        ):
            yield condition, "value", "承認の分岐条件"


def move_review_route(config, source, target):
    replacements = {"unit/" + source: "unit/" + target, "member/" + source: "member/" + target}
    changed = False
    for container, field, dependency in review_references(config, source):
        require_destination(target, dependency)
        if field == "value":
            container[field] = target
        elif field == "reviewer":
            container[field] = replacements[container[field]]
        else:
            container[field] = [replacements.get(step, step) for step in container[field]]
        changed = True
    return changed


def asset_references(db, source, target):
    moved_products = 0
    rules = db.get(DirectoryTree, "publication")
    if rules:
        config = json.loads(rules.units)
        if move_review_route(config, source, target):
            rules.units = json.dumps(config, ensure_ascii=False)
    for asset in db.scalars(select(Asset).where(Asset.removed_at.is_(None))):
        if asset.publication_request:
            pending = json.loads(asset.publication_request)
            if move_review_route(pending, source, target) or source in pending["departments"]:
                require_destination(target, "公開審査中の商品")
                pending["departments"] = replace_ids(pending["departments"], source, target)
                asset.publication_request = json.dumps(pending, ensure_ascii=False)
        if asset.owner == source:
            require_destination(target, "提供中または下書きのAPI")
            revoke_for_asset(db, asset)
            asset.owner = target
            moved_products += 1
        policy = json.loads(asset.policy or "{}")
        for field in POLICY_FIELDS:
            if source in policy.get(field, []):
                require_destination(target, "APIの公開・承認条件")
                policy[field] = replace_ids(policy[field], source, target)
                asset.policy = json.dumps(policy, ensure_ascii=False)
        offers = json.loads(asset.offers or "{}")
        for offer in offers.values():
            moved = move_review_route(offer, source, target)
            if offer.get("auto_department") == source:
                require_destination(target, "APIの公開・承認条件")
                offer["auto_department"] = target
                moved = True
            if moved:
                asset.offers = json.dumps(offers, ensure_ascii=False)
    return moved_products


def pending_steps(db, source, target):
    for grant in db.scalars(select(Access).where(Access.status == "pending")):
        form = grant.application
        if move_review_route(form, source, target) or source in form.get("departments", []):
            require_destination(target, "承認待ちの申請")
            form["departments"] = replace_ids(form.get("departments", []), source, target)
            grant.submission = json.dumps(form, ensure_ascii=False)
            if grant.stage in {"unit/" + source, "member/" + source}:
                grant.stage = grant.stage.split("/")[0] + "/" + target


def movable_grant(grant):
    return grant.status in ("pending", "approved")


def affiliation_conflict(row, destination):
    return destination is not None and row.active and destination.active


def existing_destination(db, row, identity):
    return db.get(type(row), identity) is not None


def active_source_members(db, source):
    return {row["subject"] for row in roster(db)[1] if row["unit_id"] == source}


def migrate_references(db, source, target):
    moved_products = asset_references(db, source, target)
    moved_approved_grants = 0
    pending_steps(db, source, target)
    guarded = set()
    for scoped_rule in db.scalars(
        select(ScopedOperationRule).where(ScopedOperationRule.project == source)
    ):
        if not target:
            guarded.add((scoped_rule.asset_id, scoped_rule.subject))
            db.delete(scoped_rule)
            continue
        identity = (scoped_rule.asset_id, scoped_rule.environment, target, scoped_rule.subject)
        move_record(db, scoped_rule, identity, project=target)
    if guarded:
        db.flush()
        for asset_id, subject in sorted(guarded):
            update_legacy_guard(db, asset_id, subject)
    for grant in db.scalars(select(Access).where(Access.project == source)):
        if not movable_grant(grant):
            continue
        require_destination(target, "利用申請・利用権")
        key = right_id(grant.asset_id, target, grant.environment, grant.subject or "")
        move_record(db, grant, key, id=key, project=target)
        moved_approved_grants += int(grant.status == "approved")
    for rule in db.scalars(
        select(AlertRule).where(AlertRule.project == source, AlertRule.enabled.is_(True))
    ):
        require_destination(target, "監視設定")
        key = right_id(rule.asset_id, target, rule.environment)
        move_record(db, rule, key, id=key, project=target)
    for key in db.scalars(
        select(PortalKey).where(PortalKey.project == source, PortalKey.revoked.is_(False))
    ):
        require_destination(target, "発行済みの認証情報")
        key.project = target
    limit = db.get(CredentialRule, "unit/" + source)
    if limit:
        require_destination(target, "組織のトークン上限設定")
        key = "unit/" + target
        move_record(db, limit, key, id=key)
    if not target:
        if active_source_members(db, source):
            conflict("所属者がいます。所属を解除するか移管先を選択してください")
        return moved_products, moved_approved_grants
    destinations = {
        r.subject: r for r in db.scalars(select(Affiliation).where(Affiliation.unit_id == target))
    }
    for row in db.scalars(select(Affiliation).where(Affiliation.unit_id == source)):
        destination = destinations.get(row.subject)
        if destination is None:
            db.add(
                Affiliation(
                    subject=row.subject,
                    unit_id=target,
                    title=row.title,
                    leader=row.leader,
                    active=row.active,
                )
            )
            db.delete(row)
        elif affiliation_conflict(row, destination):
            conflict("移管先に同じ所属があります。重複を解消してください")
        else:
            if row.active:
                destination.title = row.title
                destination.leader = row.leader
                destination.active = True
            db.delete(row)
    return moved_products, moved_approved_grants


def destination_problem(tree, key, target):
    """選んだ移管先の妥当性を、参照先を書き換えずに判定する。"""
    if target:
        if target not in tree or tree[target]["kind"] != tree[key]["kind"]:
            return 422, "同じ種類の移管先を選んでください"
        if key in ancestry(tree, [target]):
            return 422, "自分自身や配下の部署へ移管できません"
        if any(tree[k]["stopped"] for k in ancestry(tree, [key, target])):
            return 409, "利用停止中の組織は移管できません"
    return None


def configured_connection(db, key):
    """既存の固定接続設定がこの組織を参照するか確認する。"""
    return key in project_ids(db, configured_projects())


def direct_internal_members(db, keys):
    """外部の所属情報を混ぜず、内部の有効な直接所属者を重複なく数える。"""
    return db.scalars(
        select(Affiliation.subject)
        .where(Affiliation.unit_id.in_(keys), Affiliation.active.is_(True))
        .distinct()
    ).all()


def retire(key, target, request, actor, db, *, receipt=False):
    tree = units(db)
    retired = retired_units(db).copy()
    if key not in tree:
        if key in retired and retired[key] == target:
            return {"removed": True}
        raise HTTPException(404, "対象の組織が見つかりません")
    problem = destination_problem(tree, key, target)
    if problem:
        raise HTTPException(*problem)
    if not target and configured_connection(db, key):
        conflict("接続設定のあるプロジェクトです。移管先を選択してください")
    for child in tree.values():
        if child["parent"] == key:
            require_destination(target, "配下の部署・プロジェクト")
            child["parent"] = target
    products, grants = migrate_references(db, key, target)
    report = None
    if receipt and target:
        db.flush()
        report = {
            "source": key,
            "destination": target,
            "internal_members": len(direct_internal_members(db, [target])),
            "moved_products": products,
            "moved_approved_grants": grants,
        }
    entry = tree.pop(key)
    # 移管の連鎖は常に最終移管先を指す。削除した識別子は再発行しない。
    retired = {k: target if v == key else v for k, v in retired.items()}
    retired[key] = target
    row = db.get(DirectoryTree, "retired")
    if not row:
        row = DirectoryTree(id="retired")
        db.add(row)
    row.units = json.dumps(retired)
    audit(
        db,
        actor,
        request,
        "unit.transfer" if target else "unit.delete",
        key,
        json.dumps({"name": entry["name"], "destination": target}, ensure_ascii=False),
    )
    save_tree(db, tree)
    db.info["retired_units"] = retired
    return {"removed": True, **({"receipt": report} if report is not None else {})}


#: 未使用の部署・プロジェクトを削除する
@router.delete(
    "/workspace/units/{key}", responses={**domain_errors(403, 404, 409), 200: {"model": Removed}}
)
def delete_unit(
    #: 削除する組織の識別子
    key: str,
    request: Request,
    actor: User,
    db: DB,
):
    return retire(key, "", request, actor, db)


#: 関連する所属と利用設定を既存の組織へ移管し、移管元を廃止する
@router.post(
    "/workspace/units/{key}/transfer",
    responses={**domain_errors(409), 200: {"model": UnitTransferResult}},
)
def transfer_unit(
    #: 移管元の組織の識別子
    key: str,
    data: Transfer,
    request: Request,
    actor: User,
    db: DB,
):
    if not data.destination:
        raise HTTPException(422, "移管先を指定してください")
    return retire(key, data.destination, request, actor, db, receipt=data.receipt)


def preview_assets(db, source, needed):
    """変更を保存せず、承認経路の設定と関係する商品を重複なく数える。"""
    assets, routes = set(), set()

    def approval(config, identifier):
        references = tuple(review_references(config, source))
        for _, _, dependency in references:
            needed(dependency)
        if references:
            routes.add(identifier)
        return bool(references)

    rules = db.get(DirectoryTree, "publication")
    if rules:
        approval(json.loads(rules.units), ("publication",))
    for asset in db.scalars(select(Asset).where(Asset.removed_at.is_(None))):
        if asset.publication_request:
            pending = json.loads(asset.publication_request)
            if approval(pending, ("publication-request", asset.id)) or source in pending["departments"]:
                needed("公開審査中の商品")
                assets.add(asset.id)
        if asset.owner == source:
            needed("提供中または下書きのAPI")
            assets.add(asset.id)
        policy = json.loads(asset.policy or "{}")
        if any(source in policy.get(field, []) for field in POLICY_FIELDS):
            needed("APIの公開・承認条件")
            assets.add(asset.id)
        for environment, offer in json.loads(asset.offers or "{}").items():
            identifier = ("offer", asset.id, environment)
            if approval(offer, identifier):
                assets.add(asset.id)
            if offer.get("auto_department") == source:
                needed("APIの公開・承認条件")
                assets.add(asset.id)
                routes.add(identifier)
    return len(assets), len(routes)


def preview_grants(db, source, target, needed, block):
    pending, approved, request_routes = set(), set(), 0
    for grant in db.scalars(select(Access).where(Access.status == "pending")):
        form = grant.application
        references = tuple(review_references(form, source))
        for _, _, dependency in references:
            needed(dependency)
        if references:
            request_routes += 1
        if references or source in form.get("departments", []):
            needed("承認待ちの申請")
            pending.add(grant.id)
    for grant in db.scalars(select(Access).where(Access.project == source)):
        if not movable_grant(grant):
            continue
        needed("利用申請・利用権")
        (pending if grant.status == "pending" else approved).add(grant.id)
        if target and existing_destination(
            db, grant, right_id(grant.asset_id, target, grant.environment, grant.subject or "")
        ):
            block("移管先に同じ設定があります。重複を解消してください")
    return len(pending), len(approved), request_routes


def preview_settings(db, source, target, needed, block):
    monitoring = 0
    for rule in db.scalars(
        select(AlertRule).where(AlertRule.project == source, AlertRule.enabled.is_(True))
    ):
        monitoring += 1
        needed("監視設定")
        if target and existing_destination(db, rule, right_id(rule.asset_id, target, rule.environment)):
            block("移管先に同じ設定があります。重複を解消してください")
    credentials = len(
        list(
            db.scalars(
                select(PortalKey).where(PortalKey.project == source, PortalKey.revoked.is_(False))
            )
        )
    )
    if credentials:
        needed("発行済みの認証情報")
    limit = db.get(CredentialRule, "unit/" + source)
    if limit:
        needed("組織のトークン上限設定")
        if target and existing_destination(db, limit, "unit/" + target):
            block("移管先に同じ設定があります。重複を解消してください")
    return monitoring, credentials, int(limit is not None)


def preview_affiliations(db, source, target, block):
    if not target:
        count = len(active_source_members(db, source))
        if count:
            block("所属者がいます。所属を解除するか移管先を選択してください")
        return count
    destinations = {
        row.subject: row for row in db.scalars(select(Affiliation).where(Affiliation.unit_id == target))
    }
    rows = list(db.scalars(select(Affiliation).where(Affiliation.unit_id == source)))
    if any(affiliation_conflict(row, destinations.get(row.subject)) for row in rows):
        block("移管先に同じ所属があります。重複を解消してください")
    return len(rows)


#: 部署・プロジェクトの移管・廃止の影響を確定前に確認する
@router.get(
    "/workspace/units/{key}/lifecycle-preview",
    responses={**domain_errors(403, 404), 200: {"model": LifecyclePreview}},
    operation_id="workspaceLifecyclePreview",
)
def lifecycle_preview(
    #: 対象組織の識別子
    key: str,
    actor: User,
    db: DB,
    response: Response,
    #: 移管先の識別子。指定しなければ廃止の影響を確認する
    destination: str = "",
):
    if not actor.admin:
        raise HTTPException(403)
    tree = units(db)
    if key not in tree or tree[key]["kind"] not in {"department", "project"}:
        raise HTTPException(404, "対象の組織が見つかりません")
    blockers: list[str] = []

    def block(message):
        if message not in blockers:
            blockers.append(message)

    def needed(dependency):
        if not destination:
            block(missing_destination(dependency))

    problem = destination_problem(tree, key, destination)
    valid_destination = bool(destination) and (not problem or problem[0] != 422)
    keys = [key, destination] if valid_destination else [key]
    counts = {item["unit_id"]: item["member_count"] for item in summaries(db, keys)}
    identity = {
        "source": key,
        "destination": destination or None,
        "source_member_count": counts[key],
        "destination_member_count": counts.get(destination),
    }
    response.headers["Cache-Control"] = "no-store"
    if problem:
        status, message = problem
        block(message)
        if status == 422:
            return {**identity, "impacts": None, "blockers": blockers}
    connected = configured_connection(db, key)
    if connected and not destination:
        block("接続設定のあるプロジェクトです。移管先を選択してください")
    children = sum(child["parent"] == key for child in tree.values())
    if children:
        needed("配下の部署・プロジェクト")
    assets, routes = preview_assets(db, key, needed)
    pending, approved, pending_routes = preview_grants(db, key, destination, needed, block)
    monitoring, credentials, limits = preview_settings(db, key, destination, needed, block)
    if valid_destination:
        scoped_rules = select(ScopedOperationRule).where(ScopedOperationRule.project == key)
        if any(
            existing_destination(db, row, (row.asset_id, row.environment, destination, row.subject))
            for row in db.scalars(scoped_rules)
        ):
            block("移管先に同じ設定があります。重複を解消してください")
    affiliations = preview_affiliations(db, key, destination, block)
    return {
        **identity,
        "projected_internal_member_count": (
            len(direct_internal_members(db, [key, destination]))
            if valid_destination and not blockers
            else None
        ),
        "impacts": {
            "memberships": affiliations,
            "child_units": children,
            "products": assets,
            "review_routes": routes + pending_routes,
            "pending_requests": pending,
            "approved_grants": approved,
            "credentials": credentials,
            "connection_settings": int(connected),
            "monitoring_rules": monitoring,
            "credential_limits": limits,
        },
        "blockers": blockers,
    }
