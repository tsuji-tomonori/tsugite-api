"""ポータルと二つの呼び出し経路で、認証情報の有効期間と許可する操作を判定する。"""

import json
import re
from time import time

from app.core.diagnostics import asset_object
from app.core.offers import environment_lifetime
from app.core.openapi import path_items
from app.core.scoped_operation_compat import actual_global_rule, has_global_restrictions
from app.core.workspace import ancestry, units
from fastapi import HTTPException
from sqlalchemy import select
from tsugite_db.models import Access, Asset, CredentialRule, PortalKey, ScopedOperationRule

# 商品IDは小文字の16進数32桁。旧コードが scopes を読むと全商品を拒否する番兵。
ENVIRONMENT_SCOPE_V1 = "environment-scope:v1"
ENVIRONMENTS = frozenset({"sandbox", "staging", "production"})


def stored_scope(key):
    """旧版からは利用不能な環境キーだけを、妥当な保存済みの商品・環境へ展開する。"""
    ids = json.loads(key.scopes)
    config = json.loads(key.config or "{}") if key.mode else {}
    if not isinstance(ids, list) or not isinstance(config, dict):
        raise HTTPException(403, "認証情報の環境指定が無効です")
    if ENVIRONMENT_SCOPE_V1 not in ids and "environments" not in config:
        return ids, None
    environments = config.get("environments")
    if (
        ids != [ENVIRONMENT_SCOPE_V1]
        or not isinstance(environments, dict)
        or not environments
        or any(
            not re.fullmatch("[0-9a-f]{32}", asset_id)
            or not isinstance(env, str)
            or env not in ENVIRONMENTS
            for asset_id, env in environments.items()
        )
    ):
        raise HTTPException(403, "認証情報の環境指定が無効です")
    return sorted(environments), environments


def clock():
    return int(time())


def operations(asset):
    spec = asset_object(asset, "spec")
    return sorted(
        f"{m.upper()} {p}"
        for p, item in path_items(spec)
        for m in item
        if m in ("get", "post", "put", "patch", "delete")
    )


def individual(db, key, subject):
    rule = actual_global_rule(db, key, subject)
    return json.loads(rule.ops) if rule and rule.ops is not None else None


def scoped_individual(db, asset_id, environment, project, subject):
    """指定された版・環境・共有利用プロジェクトで本人にだけ適用する追加制限。"""
    rule = db.get(ScopedOperationRule, (asset_id, environment, project, subject))
    return json.loads(rule.ops) if rule is not None else None


def check_scoped_operation(db, asset, actor, operation, project, environment):
    """既存の認可を通過した呼び出しを、本人の追加制限によってのみ絞る。"""
    if actor.machine:
        return
    allowed = scoped_individual(db, asset.id, environment, project, actor.subject)
    if allowed is not None and operation not in allowed:
        raise HTTPException(403, "この共有利用プロジェクト・環境で本人に操作が許可されていません")


def minutes(db, identity):
    row = db.get(CredentialRule, identity)
    return row.limit_minutes if row else None


def unit_bounds(db, project, departments=()):
    tree = units(db)
    return [
        {"name": tree.get(k, {}).get("name", k), "minutes": n}
        for k in sorted(ancestry(tree, {project, *departments}))
        if (n := minutes(db, "unit/" + k)) is not None
    ]


def approved_assets(db, project, subject):
    return set(
        db.scalars(
            select(Access.asset_id).where(
                Access.project == project,
                Access.status == "approved",
                (Access.subject.is_(None)) | (Access.subject == subject),
            )
        )
    )


def approved_environments(db, project, subject, *, shared_only=False):
    """同じ所属先で承認済みの環境を本人用または共有用に分けて返す。"""
    audience = Access.subject.is_(None)
    if not shared_only:
        audience = audience | (Access.subject == subject)
    rows = db.execute(
        select(Access.asset_id, Access.environment).where(
            Access.project == project, Access.status == "approved", audience
        )
    )
    choices = {}
    for asset_id, environment in rows:
        choices.setdefault(asset_id, set()).add(environment)
    return choices


def selected_environments(db, data, actor, rows):
    """明示した環境が対象商品と本人または共有の承認済み利用権に対応することを確かめる。"""
    if data.environments is None:
        return None
    selected = set(data.api_ids)
    if not selected or selected != set(data.environments):
        raise HTTPException(422, "選択したすべてのAPIについて対象環境を一つずつ指定してください")
    rights = approved_environments(db, data.project, actor.subject, shared_only=data.kind == "shared")
    for asset_id, env in data.environments.items():
        if env not in asset_object(rows[asset_id], "targets") or env not in rights.get(asset_id, ()):
            raise HTTPException(403, "選択した環境の承認済み利用権が必要です")
    return dict(sorted(data.environments.items()))


def effective(db, project, departments, assets, *, environment=None):
    bounds = unit_bounds(db, project, departments)
    keys = tuple(assets)
    caps = [minutes(db, "api/" + key) or 60 for key in keys]
    if environment:
        caps.extend(
            environment_lifetime(asset, environment) or 60
            for key in keys
            if (asset := db.get(Asset, key)) is not None
        )
    return min([60] + [r["minutes"] for r in bounds] + caps)


def check_operation(db, asset, actor, operation, project, *, environment=None):
    limits = min(
        effective(db, project, actor.departments, [asset.id]),
        environment_lifetime(asset, environment) or 60,
    )
    key = db.get(PortalKey, actor.key_id) if actor.key_id else None
    if key and not key.mode:
        starts = [key.created or 0]
        if actor.issued:
            starts.append(actor.issued)
        if not starts[0] or clock() >= min(starts) + limits * 60:
            raise HTTPException(401, "APIキーの有効期限が切れました")
    elif actor.issued:
        if clock() >= actor.issued + limits * 60:
            raise HTTPException(401, "このAPIの有効期限を超えました")
    elif limits < 60:
        raise HTTPException(401, "このAPIには発行時刻を確認できるトークンが必要です")
    if key and key.mode:
        if actor.generation != key.revision:
            raise HTTPException(401, "認証情報が更新されました")
        config = json.loads(key.config)
        allowed = config["operations"].get(asset.id)
        if allowed is not None and operation not in allowed:
            raise HTTPException(403, "この認証情報では操作できません")
    if actor.machine and key and not key.mode:
        # A project member can issue a legacy shared key. It cannot replace a
        # named person on an API where the provider has set individual rules.
        if has_global_restrictions(db, asset.id):
            raise HTTPException(403, "このAPIには本人の認証またはシステム認証が必要です")
    allowed = individual(db, asset.id, actor.subject)
    if allowed is not None and operation not in allowed:
        raise HTTPException(403, "この利用者には操作が許可されていません")

    if environment is not None:
        check_scoped_operation(db, asset, actor, operation, project, environment)
